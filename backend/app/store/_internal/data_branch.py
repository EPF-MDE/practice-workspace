from __future__ import annotations

import base64
from collections.abc import Callable

from pydantic import BaseModel, ConfigDict, TypeAdapter

from app.github_app import data_branch_lock
from app.store._internal.github_api import GitHubApi
from app.store._internal.unavailable import StoreUnavailable

DATA_RETRIES = 5


class _ContentItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    name: str
    path: str
    sha: str


_FOLDER = TypeAdapter(list[_ContentItem])


class DataBranch:
    def __init__(self, api: GitHubApi, branch: str, sleep: Callable[[float], None]):
        self._api = api
        self._branch = branch
        self._sleep = sleep
        self._data_branch_lock = data_branch_lock(api.repository, branch)

    def write(self, files: dict[str, bytes], message: str) -> str:
        with self._data_branch_lock:
            commit = ""
            for path, data in files.items():
                commit = self._put_file(path, data, message)
            return commit

    def read(self, path: str, ref: str | None = None) -> bytes:
        return self._api.call(
            "GET",
            f"contents/{path}",
            params={"ref": ref or self._branch},
            headers={"Accept": "application/vnd.github.raw+json"},
        ).content

    def read_if_there(self, path: str, ref: str | None = None) -> bytes | None:
        response = self._api.call(
            "GET",
            f"contents/{path}",
            handled=frozenset({404}),
            params={"ref": ref or self._branch},
            headers={"Accept": "application/vnd.github.raw+json"},
        )
        return None if response.status_code == 404 else response.content

    def names(self, folder: str) -> list[str]:
        return [item.name for item in self._inside(folder)]

    def create(self, path: str, data: bytes, message: str) -> bool:
        with self._data_branch_lock:
            response = self._api.call(
                "PUT",
                f"contents/{path}",
                handled=frozenset({409, 422}),
                json={
                    "message": message,
                    "content": base64.b64encode(data).decode(),
                    "branch": self._branch,
                },
            )
        return response.status_code not in (409, 422)

    def _put_file(self, path: str, data: bytes, message: str) -> str:
        for attempt in range(DATA_RETRIES):
            body = {
                "message": message,
                "content": base64.b64encode(data).decode(),
                "branch": self._branch,
            }
            current = self._file_sha(path)
            if current:
                body["sha"] = current
            response = self._api.call(
                "PUT", f"contents/{path}", handled=frozenset({409}), json=body
            )
            if response.status_code == 409:
                self._sleep(0.5 * (attempt + 1))
                continue
            sha: str = response.json()["commit"]["sha"]
            return sha
        raise StoreUnavailable(f"{self._branch} kept moving: {path} not written")

    def _file_sha(self, path: str) -> str | None:
        folder = path.rsplit("/", 1)[0]
        return next(
            (item.sha for item in self._inside(folder) if item.path == path),
            None,
        )

    def _inside(self, folder: str) -> list[_ContentItem]:
        response = self._api.call(
            "GET",
            f"contents/{folder}",
            handled=frozenset({404}),
            params={"ref": self._branch},
        )
        if response.status_code == 404:
            return []
        return _FOLDER.validate_json(response.content)
