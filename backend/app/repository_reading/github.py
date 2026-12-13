from __future__ import annotations

import logging
import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Protocol

import httpx
from pydantic import BaseModel, BeforeValidator, Field, ValidationError

from app.github_app import API, HEADERS, InstallationAuth, private_key_from_base64
from app.roster import Repository


@dataclass(frozen=True)
class Response:
    status: int
    body: Any
    next_page: str | None = None


class GitHub(Protocol):
    def get(self, path: str) -> Response: ...


class GitHubError(RuntimeError):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class RateLimited(GitHubError):
    pass


logger = logging.getLogger(__name__)

_MAX_RATE_LIMIT_WAIT = 60
_REFUSED = (403, 429)


_NEXT = re.compile(r'<https://api\.github\.com(/[^>]+)>;\s*rel="next"')


def next_page_path(link_header: str | None) -> str | None:
    if not link_header:
        return None
    m = _NEXT.search(link_header)
    return m.group(1).lstrip("/") if m else None


INSTALLED_TTL = 15 * 60

TokenFor = Callable[[Repository], str]


@dataclass(frozen=True)
class Retries:
    waits_after_a_failure: tuple[float, ...] = ()
    always_waits_for_the_reset: bool = False


def _says_nothing(until: float) -> None:
    pass


class HttpGitHub:
    def __init__(
        self,
        token: TokenFor,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], float] = time.time,
        retries: Retries = Retries(),
        waiting_until: Callable[[float], None] = _says_nothing,
    ):
        self._token = token
        self._client = client or httpx.Client(base_url=API, timeout=30)
        self._sleep = sleep
        self._now = now
        self._retries = retries
        self._waiting_until = waiting_until

    def get(self, path: str) -> Response:
        r = self._answer(path)
        refusals = 0
        while (wait := self._log_refusal_and_wait(path, r)) is not None:
            refusals += 1
            self._wait_for_the_reset(path, r, wait, refusals)
            r = self._answer(path)
        if r.status_code >= 500:
            raise GitHubError(f"GET {path}: {r.status_code}", r.status_code)
        try:
            body = r.json()
        except ValueError:
            body = None
        return Response(
            r.status_code,
            body,
            _next_page_in_repository_of(next_page_path(r.headers.get("link")), path),
        )

    def _wait_for_the_reset(
        self, path: str, r: httpx.Response, wait: float, refusals: int
    ) -> None:
        if self._retries.always_waits_for_the_reset:
            if refusals > 1:
                wait = max(wait, _MAX_RATE_LIMIT_WAIT)
        elif refusals > 1:
            raise RateLimited(f"GET {path}: {r.status_code}")
        else:
            wait = min(wait, _MAX_RATE_LIMIT_WAIT)
        self._waiting_until(self._now() + wait)
        self._sleep(wait)

    def _answer(self, path: str) -> httpx.Response:
        for wait in self._retries.waits_after_a_failure:
            try:
                r = self._send(path)
                if r.status_code < 500:
                    return r
            except httpx.TransportError:
                pass
            except httpx.HTTPStatusError as refused:
                if refused.response.status_code < 500:
                    raise
            self._sleep(wait)
        return self._send(path)

    def _send(self, path: str) -> httpx.Response:
        try:
            token = self._token(repository_of(path))
        except httpx.HTTPStatusError as refused:
            if self._retries.always_waits_for_the_reset and _is_rate_limited(
                refused.response
            ):
                return refused.response
            raise
        return self._client.get(
            "/" + path.lstrip("/"),
            headers={**HEADERS, "Authorization": f"Bearer {token}"},
        )

    def _log_refusal_and_wait(self, path: str, r: httpx.Response) -> float | None:
        if r.status_code not in _REFUSED:
            return None
        _warn_refused(path, r)
        if not _is_rate_limited(r):
            return None
        limit = _RateLimit.model_validate(dict(r.headers))
        if "retry_after" in limit.model_fields_set:
            wait = limit.retry_after
        else:
            wait = None if limit.reset is None else limit.reset - self._now()
        if wait is None:
            return _MAX_RATE_LIMIT_WAIT
        return max(wait, 0)


def _warn_refused(path: str, r: httpx.Response) -> None:
    logger.warning(
        "GitHub answered GET %s with %s: retry-after=%s "
        "x-ratelimit-remaining=%s x-ratelimit-reset=%s message=%r",
        path,
        r.status_code,
        r.headers.get("retry-after"),
        r.headers.get("x-ratelimit-remaining"),
        r.headers.get("x-ratelimit-reset"),
        _message(r),
    )


def _seconds(header: object) -> float | None:
    try:
        seconds = float(str(header))
    except ValueError:
        return None
    return seconds if math.isfinite(seconds) else None


_Seconds = Annotated[float | None, BeforeValidator(_seconds)]


class _RateLimit(BaseModel):
    retry_after: _Seconds = Field(None, alias="retry-after")
    remaining: _Seconds = Field(None, alias="x-ratelimit-remaining")
    reset: _Seconds = Field(None, alias="x-ratelimit-reset")


def _is_rate_limited(r: httpx.Response) -> bool:
    limit = _RateLimit.model_validate(dict(r.headers))
    return r.status_code in _REFUSED and (
        "retry_after" in limit.model_fields_set or limit.remaining == 0
    )


class _Refusal(BaseModel):
    message: str | None = None


def _message(r: httpx.Response) -> str | None:
    try:
        return _Refusal.model_validate_json(r.content).message
    except ValidationError:
        return None


def repository_of(path: str) -> Repository:
    return Repository("/".join(path.lstrip("/").split("/")[1:3]))


def _next_page_in_repository_of(next_page: str | None, path: str) -> str | None:
    if not next_page or not path.lstrip("/").startswith("repos/"):
        return next_page
    parts = next_page.split("/", 2)
    if parts[0] != "repositories" or len(parts) < 3:
        return next_page
    return f"repos/{repository_of(path)}/{parts[2]}"


def static_token(token: str) -> TokenFor:
    return lambda repository: token


class _Installation(BaseModel):
    id: int


def repository_tokens(
    app_id: str,
    private_key_base64: str,
    installation_id: str = "",
    clock: Callable[[], float] = time.monotonic,
    raises_passing_failures: bool = False,
) -> TokenFor:
    pem = private_key_from_base64(private_key_base64)

    def installed(repository: Repository) -> Callable[[], str] | None:
        app_jwt = InstallationAuth(app_id, pem, "").app_jwt()
        found = httpx.get(
            f"{API}/repos/{repository}/installation",
            headers={**HEADERS, "Authorization": f"Bearer {app_jwt}"},
            timeout=20,
        )
        if raises_passing_failures and (
            found.status_code >= 500 or _is_rate_limited(found)
        ):
            found.raise_for_status()
        if found.status_code != 200:
            return None
        installation = _Installation.model_validate(found.json())
        return InstallationAuth(app_id, pem, str(installation.id)).token

    return tokens_per_repository(
        installed,
        installation_token(app_id, private_key_base64, installation_id),
        clock,
    )


@dataclass(frozen=True)
class _InstallationLookup:
    asked_at: float
    token: Callable[[], str] | None


def tokens_per_repository(
    installed: Callable[[Repository], Callable[[], str] | None],
    default: Callable[[], str],
    clock: Callable[[], float] = time.monotonic,
) -> TokenFor:
    seen: dict[str, _InstallationLookup] = {}

    def token(repository: Repository) -> str:
        key = repository.lower()
        lookup = seen.get(key)
        if lookup is None or (
            lookup.token is None and clock() - lookup.asked_at > INSTALLED_TTL
        ):
            lookup = seen[key] = _InstallationLookup(clock(), installed(repository))
        return (lookup.token or default)()

    return token


def installation_token(
    app_id: str, private_key_base64: str, installation_id: str = ""
) -> Callable[[], str]:
    pem = private_key_from_base64(private_key_base64)
    if not installation_id:
        app_jwt = InstallationAuth(app_id, pem, "").app_jwt()
        found = httpx.get(
            f"{API}/app/installations",
            headers={**HEADERS, "Authorization": f"Bearer {app_jwt}"},
            timeout=20,
        )
        found.raise_for_status()
        if not found.json():
            raise GitHubError(
                "The GitHub App has no installation: install it (read-only) "
                "on an account first, or pass another token."
            )
        installation_id = str(found.json()[0]["id"])
    return InstallationAuth(app_id, pem, installation_id).token
