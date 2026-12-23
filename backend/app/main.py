from __future__ import annotations

import logging
import os
import secrets
import sys
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import posthog
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import (
    auth,
    course,
    dashboard,
    eval_path,
    group_session,
    observability,
    posting,
    practice,
)
from app.auth import FakeIdentity, GitHubIdentity, Identity
from app.closing.confirmations import Confirmations
from app.course import Course, load_course
from app.evidence_panel import (
    AccessCheck,
    AppAccessCheck,
    FakeAccessCheck,
    LazyRepositoryReadingSource,
    OfflineRepositoryReading,
    RepositoryReadingSource,
)
from app.evidence_reading import (
    EvidenceReading,
    NoEvidenceReading,
    RecordFiles,
    StoredRecords,
)
from app.link_content import HostedLinkReader, LinkReader
from app.practice import SEND_TOO_LARGE, STORE_UNAVAILABLE
from app.proposals import Proposals, proposer_for
from app.proposals import router as proposals_router
from app.repository_reading import (
    DirectoryReadings,
    GitHub,
    GitHubWorkspaceData,
    HttpGitHub,
    RepositoryReader,
    WorkspaceDataReadings,
    repository_tokens,
)
from app.roster import RosterError, RosterSource, roster_from_settings
from app.settings import ConfigurationError, Settings, get_settings
from app.store import GitHubStore, InMemoryStore, SendTooLarge, Store, StoreUnavailable

logger = logging.getLogger("app")
request_logger = logging.getLogger("app.requests")
LOGGED_ROUTES = ("/api/", "/auth/")
UNLOGGED_ROUTES = ("/api/health",)

ENGINE = "practice-workspace"
BACKEND = Path(__file__).resolve().parents[1]
STATIC_CANDIDATES = (BACKEND / "static", BACKEND.parent / "frontend" / "dist")
REVISION_FILE = BACKEND / "REVISION"
FAKE_REPOSITORY_READINGS = BACKEND / "tests" / "fixtures"
FAKE_EVIDENCE_RECORDS = "evidence-records"
FAKE_QUESTION_SETS = "question-sets"


def _on_azure() -> bool:
    return bool(os.environ.get("WEBSITE_SITE_NAME"))


def _revision() -> str:
    return REVISION_FILE.read_text().strip() if REVISION_FILE.exists() else "unknown"


def default_roster(settings: Settings, course: Course) -> RosterSource:
    return roster_from_settings(
        settings, set(course.groups), course.roster_names_evidence_projects
    )


def started_roster(
    roster: RosterSource | None, settings: Settings, course: Course
) -> RosterSource:
    try:
        source = roster or default_roster(settings, course)
        source.current()
    except RosterError as error:
        raise ConfigurationError(f"The Roster cannot be served: {error}") from error
    return source


def default_identity(settings: Settings) -> Identity:
    if settings.sign_in == "fake":
        return FakeIdentity()
    return GitHubIdentity(
        settings.github_app_client_id, settings.github_app_client_secret
    )


def default_course(settings: Settings) -> Course:
    if not settings.course_folder:
        raise ConfigurationError("No Course folder: set WORKSPACE_COURSE_FOLDER")
    loading = load_course(settings.course_folder)
    if loading.course is None:
        raise ConfigurationError(
            f"The Course folder {settings.course_folder} cannot be served:\n"
            + "\n".join(f"- {problem}" for problem in loading.problems)
        )
    return loading.course


def default_store(settings: Settings, clock: Callable[[], datetime]) -> Store:
    if settings.store == "memory":
        if _on_azure():
            logger.warning(
                "WORKSPACE_STORE=memory: every send is lost when the app restarts"
            )
        return InMemoryStore(clock=clock)
    return GitHubStore.from_settings(settings, clock)


def _fake_repository_reading(settings: Settings) -> bool:
    if settings.repository_reading == "auto":
        return settings.sign_in == "fake"
    return settings.repository_reading == "fake"


def _fake_readings_folder(settings: Settings) -> Path:
    if settings.repository_readings_dir:
        return Path(settings.repository_readings_dir)
    return FAKE_REPOSITORY_READINGS


def _unpaced() -> posting.Pace:
    return posting.Pace(per_minute=sys.maxsize, per_hour=sys.maxsize)


def with_fake_question_sets(
    store: Store, settings: Settings, roster: RosterSource
) -> Store:
    folder = _fake_readings_folder(settings) / FAKE_QUESTION_SETS
    if settings.store != "memory" or not _fake_repository_reading(settings):
        return store
    if not folder.is_dir():
        return store
    report = posting.post(
        folder, posting.QUESTION_SETS, roster.current(), store, pace=_unpaced()
    )
    for line in report.lines():
        logger.info("Fake question sets: %s", line)
    return store


def default_proposals(
    settings: Settings,
    course: Course,
    store: Store,
    roster: RosterSource,
    clock: Callable[[], datetime],
) -> Proposals:
    return Proposals(
        store,
        lambda: list(roster.current()),
        proposer_for(settings, [level.id for level in course.scale.levels]),
        course.scale,
        settings,
        clock,
        default_link_reader(settings),
        course.calendar.reading_day_at,
    )


def default_link_reader(settings: Settings) -> LinkReader | None:
    if _fake_repository_reading(settings):
        return None
    if not (settings.github_app_id and settings.github_app_private_key_base64):
        return HostedLinkReader(None)

    def github() -> GitHub:
        return HttpGitHub(
            repository_tokens(
                settings.github_app_id,
                settings.github_app_private_key_base64,
                settings.github_app_installation_id,
            )
        )

    return HostedLinkReader(github)


def default_evidence_reading(
    settings: Settings, store: Store, roster: RosterSource
) -> EvidenceReading:
    if settings.store == "github":
        return StoredRecords(store, roster.current)
    if _fake_repository_reading(settings):
        return RecordFiles(_fake_readings_folder(settings) / FAKE_EVIDENCE_RECORDS)
    return NoEvidenceReading()


def default_repository_reading(settings: Settings) -> RepositoryReadingSource:
    if _fake_repository_reading(settings):
        folder = _fake_readings_folder(settings)
        return OfflineRepositoryReading(
            DirectoryReadings(folder) if folder.is_dir() else None
        )
    settings.require("Reading repositories through GitHub", "repository")

    def build() -> RepositoryReadingSource:
        token = repository_tokens(
            settings.github_app_id,
            settings.github_app_private_key_base64,
            settings.github_app_installation_id,
        )
        data = GitHubWorkspaceData.from_settings(settings)
        return RepositoryReader(HttpGitHub(token), WorkspaceDataReadings(data))

    return LazyRepositoryReadingSource(build)


def default_access_check(settings: Settings) -> AccessCheck:
    if _fake_repository_reading(settings):
        return FakeAccessCheck()
    return AppAccessCheck(
        settings.github_app_id, settings.github_app_private_key_base64
    )


def create_app(
    settings: Settings | None = None,
    roster: RosterSource | None = None,
    identity: Identity | None = None,
    store: Store | None = None,
    repository_reading: RepositoryReadingSource | None = None,
    access_check: AccessCheck | None = None,
    evidence_reading: EvidenceReading | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    posthog_client: posthog.Posthog | None = None,
    proposals: Proposals | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    if _on_azure():
        if settings.sign_in != "github":
            raise ConfigurationError("WORKSPACE_SIGN_IN=fake is refused on Azure")
        if not settings.session_secret:
            raise ConfigurationError("WORKSPACE_SESSION_SECRET missing")
    observability.check_settings(
        settings.posthog_project_token,
        settings.posthog_host,
        settings.posthog_environment,
    )
    revision = _revision()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.signals = (
            observability.connect(posthog_client)
            if posthog_client is not None
            else observability.start(
                ENGINE,
                settings.posthog_project_token,
                settings.posthog_host,
                settings.posthog_environment,
            )
        )
        logging.getLogger("app").setLevel(logging.INFO)
        logger.info("%s %s started", ENGINE, revision)
        stop_proposing = (
            app.state.proposals.tick_in_background() if proposals is None else None
        )
        yield
        if stop_proposing is not None:
            stop_proposing()
        app.state.signals.shutdown()

    app = FastAPI(
        title="Practice workspace",
        lifespan=lifespan,
        generate_unique_id_function=lambda route: (
            f"{route.tags[0]}-{route.name}" if route.tags else route.name
        ),
    )
    app.state.settings = settings
    app.state.course = default_course(settings)
    app.state.roster = started_roster(roster, settings, app.state.course)
    app.state.identity = identity or default_identity(settings)
    app.state.store = (
        store
        if store is not None
        else with_fake_question_sets(
            default_store(settings, clock), settings, app.state.roster
        )
    )
    app.state.repository_reading = (
        repository_reading
        if repository_reading is not None
        else default_repository_reading(settings)
    )
    app.state.access_check = (
        access_check if access_check is not None else default_access_check(settings)
    )
    app.state.evidence_reading = (
        evidence_reading
        if evidence_reading is not None
        else default_evidence_reading(settings, app.state.store, app.state.roster)
    )
    app.state.clock = clock
    app.state.confirmations = Confirmations()
    app.state.group_sessions = group_session.GroupSessions()
    app.state.solo_sessions = group_session.SoloSessions(app.state.store)
    app.state.eval_paths = eval_path.EvalPaths()
    app.state.proposals = proposals or default_proposals(
        settings, app.state.course, app.state.store, app.state.roster, clock
    )
    app.state.signals = observability.Signals()

    @app.middleware("http")
    async def errors_to_posthog(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        github_id = request.session.get(auth.SESSION_ID)
        started = time.monotonic()
        status = 500
        try:
            with request.app.state.signals.request_context(
                str(github_id) if github_id else None, path=request.url.path
            ):
                response = await call_next(request)
            status = response.status_code
        finally:
            _log_request(request, status, started)
        response.headers["X-Revision"] = revision
        return response

    @app.exception_handler(StoreUnavailable)
    async def store_unavailable(
        request: Request, error: StoreUnavailable
    ) -> JSONResponse:
        logger.warning(
            "Store unavailable on %s %s: %s", request.method, request.url.path, error
        )
        return JSONResponse(
            {"detail": STORE_UNAVAILABLE},
            status_code=503,
            headers={"Retry-After": "60"},
        )

    @app.exception_handler(SendTooLarge)
    async def send_too_large(request: Request, error: SendTooLarge) -> JSONResponse:
        logger.warning(
            "Send too large on %s %s: %s", request.method, request.url.path, error
        )
        return JSONResponse({"detail": SEND_TOO_LARGE}, status_code=422)

    app.exception_handler(RequestValidationError)(practice.validation_error)

    auth.add_session(
        app,
        settings.session_secret,
        https_only=settings.public_url.startswith("https://"),
        clock=clock,
    )

    app.include_router(auth.router)
    app.include_router(course.router)
    app.include_router(practice.router)
    app.include_router(group_session.router)
    app.include_router(eval_path.router)
    app.include_router(dashboard.router)
    app.include_router(proposals_router)

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, Any]:
        return {"status": "ok", "revision": revision}

    @app.get("/api/health/error", include_in_schema=False)
    def error_check(key: str = "") -> None:
        if not settings.error_check_key or not secrets.compare_digest(
            key, settings.error_check_key
        ):
            raise HTTPException(404)
        raise RuntimeError(f"Error check on {ENGINE} {revision}: raised on purpose")

    _serve_frontend(app)
    return app


def _log_request(request: Request, status: int, started: float) -> None:
    route = getattr(request.scope.get("route"), "path", "")
    if not route.startswith(LOGGED_ROUTES) or route.startswith(UNLOGGED_ROUTES):
        return
    request_logger.info(
        "%s %s %s",
        request.method,
        route,
        status,
        extra={
            "event": "request",
            "method": request.method,
            "route": route,
            "status": status,
            "duration_ms": round((time.monotonic() - started) * 1000),
            "login": getattr(request.state, "login", None),
        },
    )


def _serve_frontend(app: FastAPI) -> None:
    static = next(
        (path for path in STATIC_CANDIDATES if (path / "index.html").exists()), None
    )
    if static is None:
        return
    if (static / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=static / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith(("api/", "auth/")):
            raise HTTPException(404)
        file = (static / path).resolve()
        if path and file.is_file() and file.is_relative_to(static):
            return FileResponse(file)
        return FileResponse(static / "index.html")


def _app() -> FastAPI:
    return create_app()


def __getattr__(name: str) -> FastAPI:
    if name == "app":
        globals()["app"] = instance = _app()
        return instance
    raise AttributeError(name)
