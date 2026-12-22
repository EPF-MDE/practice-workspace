import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any, NamedTuple, Protocol
from zoneinfo import ZoneInfo

import httpx
import pytest
from courses_under_test import EVERY_FIXTURE, CourseFolder, OnTheRoster
from fake_github import FakeGitHub
from fastapi.testclient import TestClient

from app.auth import FakeIdentity, Identity
from app.evidence_panel import (
    AccessCheck,
    FakeAccessCheck,
    OfflineRepositoryReading,
    RepositoryReadingSource,
)
from app.main import create_app
from app.proposals import Proposals
from app.repository_reading import RepositoryReading, StudentToRead
from app.roster import Repository, RosterSource, Student
from app.settings import Settings
from app.store import GitHubStore, InMemoryStore, Store

FIXTURE_TIME_ZONE = ZoneInfo("Europe/Paris")
FIXTURE_CLOSE = datetime(2030, 6, 14, 23, 59, tzinfo=FIXTURE_TIME_ZONE)
FIXTURE_READING_DAY = datetime(2030, 7, 4, 23, 59, tzinfo=FIXTURE_TIME_ZONE)
BEFORE_THE_CLOSE = datetime(2030, 6, 1, tzinfo=FIXTURE_TIME_ZONE)
AFTER_THE_CLOSE = datetime(2030, 6, 20, tzinfo=FIXTURE_TIME_ZONE)
AFTER_THE_READING_DAY = datetime(2030, 7, 10, tzinfo=FIXTURE_TIME_ZONE)


class CountedReading(OfflineRepositoryReading):
    def __init__(self) -> None:
        super().__init__()
        self.asked: list[str] = []

    def read(self, student: StudentToRead) -> RepositoryReading:
        self.asked.append(student.evidence_project)
        return super().read(student)


@pytest.fixture(params=EVERY_FIXTURE, ids=lambda course: course.label)
def course(request: pytest.FixtureRequest) -> CourseFolder:
    chosen: CourseFolder = request.param
    return chosen


@pytest.fixture
def student(course: CourseFolder) -> OnTheRoster:
    return course.student


@pytest.fixture
def roster_csv(course: CourseFolder) -> str:
    return course.roster_csv


@pytest.fixture
def test_settings(course: CourseFolder) -> Settings:
    return Settings(
        _env_file=None,
        session_secret="test-secret",
        sign_in="fake",
        public_url="http://testserver",
        course_folder=str(course.folder),
        roster_file=str(course.roster_file),
    )


@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()


def store_on(github: FakeGitHub) -> GitHubStore:
    return GitHubStore(github.client(), github.repository, github.store_app_slug)


class MakeClient(Protocol):
    def __call__(
        self,
        settings: Settings | None = None,
        roster: RosterSource | None = None,
        identity: Identity | None = None,
        store: Store = ...,
        repository_reading: RepositoryReadingSource | None = None,
        access_check: AccessCheck | None = None,
        now: datetime = BEFORE_THE_CLOSE,
        clock: Callable[[], datetime] | None = None,
        proposals: Proposals | None = None,
    ) -> TestClient: ...


@pytest.fixture
def make_client(test_settings: Settings, store: InMemoryStore) -> MakeClient:
    def make(
        settings: Settings | None = None,
        roster: RosterSource | None = None,
        identity: Identity | None = None,
        store: Store = store,
        repository_reading: RepositoryReadingSource | None = None,
        access_check: AccessCheck | None = None,
        now: datetime = BEFORE_THE_CLOSE,
        clock: Callable[[], datetime] | None = None,
        proposals: Proposals | None = None,
    ) -> TestClient:
        read_clock = clock or (lambda: now)
        if isinstance(store, InMemoryStore):
            store.clock = read_clock
        app = create_app(
            settings=settings or test_settings,
            roster=roster,
            identity=identity or FakeIdentity(),
            store=store,
            repository_reading=repository_reading,
            access_check=access_check,
            clock=read_clock,
            proposals=proposals,
        )
        return TestClient(app)

    return make


@pytest.fixture
def client(make_client: MakeClient) -> TestClient:
    return make_client()


def sign_in(client: TestClient, github_id: int) -> httpx.Response:
    response: httpx.Response = client.get(
        "/auth/login", params={"github_id": github_id}
    )
    return response


@pytest.fixture
def signed_in(client: TestClient, student: OnTheRoster) -> TestClient:
    sign_in(client, student.github_id)
    return client


class Counted(NamedTuple):
    client: TestClient
    writes: Callable[[], int]


class CountedStore(NamedTuple):
    store: Store
    writes: Callable[[], int]


@pytest.fixture(params=["memory", "github"])
def counted_store(request: pytest.FixtureRequest) -> CountedStore:
    if request.param == "memory":
        memory = InMemoryStore()
        return CountedStore(memory, lambda: memory.writes)
    github = FakeGitHub()
    return CountedStore(store_on(github), lambda: github.write_requests)


@pytest.fixture
def counted(
    counted_store: CountedStore, make_client: MakeClient, student: OnTheRoster
) -> Counted:
    store, writes = counted_store
    client = make_client(
        store=store,
        repository_reading=OfflineRepositoryReading(),
        access_check=FakeAccessCheck(),
    )
    sign_in(client, student.github_id)
    return Counted(client, writes)


def c1_levels(**by_point: str | tuple[str, str]) -> dict[str, Any]:
    rated: dict[str, dict[str, str | None]] = {}
    for letter, value in by_point.items():
        level, link = value if isinstance(value, tuple) else (value, None)
        rated[f"C1.{letter}"] = {"level": level, "link": link}
    return {"levels": rated}


@pytest.fixture
def info_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app")


def made_up_group(size: int, repository: str = "") -> list[Student]:
    return [
        Student(
            5000 + n, f"student-{n}", f"Student {n}", "Willow", Repository(repository)
        )
        for n in range(size)
    ]
