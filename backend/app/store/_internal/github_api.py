from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx

from app.store._internal.unavailable import StoreUnavailable

PER_PAGE = 100


class GitHubApi:
    def __init__(
        self,
        http: httpx.Client,
        repository: str,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self._http = http
        self.repository = repository
        self._clock = clock
        self._written_at: list[datetime] = []
        self._written_lock = threading.Lock()

    def writes_since(self, instant: datetime) -> int:
        with self._written_lock:
            return sum(1 for at in self._written_at if at > instant)

    def call(
        self,
        method: str,
        path: str,
        handled: frozenset[int] = frozenset(),
        **kwargs: Any,
    ) -> httpx.Response:
        return self._request(
            method, f"/repos/{self.repository}/{path}", handled, **kwargs
        )

    def all_pages(self, path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        response = self.call("GET", path, params={**params, "per_page": PER_PAGE})
        while True:
            items += response.json()
            following = response.links.get("next", {}).get("url")
            if not following:
                return items
            response = self._request("GET", following, frozenset())

    def _request(
        self, method: str, url: str, handled: frozenset[int], **kwargs: Any
    ) -> httpx.Response:
        if method != "GET":
            with self._written_lock:
                self._written_at.append(self._clock())
        try:
            response = self._http.request(method, url, **kwargs)
        except httpx.HTTPError as error:
            raise StoreUnavailable(f"GitHub did not answer: {error}") from error
        if response.is_error and response.status_code not in handled:
            raise StoreUnavailable(
                f"GitHub answered {response.status_code} to {method} {url}"
            )
        return response
