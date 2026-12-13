from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ConfigDict, Field

from .content import LinkContent, cut, pull_request_text
from .where import Kind, Where

API = "https://gitlab.com/api/v4"
OK = 200
README = "readme"


class _Read(BaseModel):
    model_config = ConfigDict(extra="ignore")


class _MergeRequest(_Read):
    title: str
    description: str | None = None
    sha: str


class _Diff(_Read):
    new_path: str
    diff: str = ""


class _Commit(_Read):
    committed_date: datetime


class _Entry(_Read):
    name: str
    path: str
    type: str


class _Listing(_Read):
    entries: list[_Entry] = Field(default_factory=list)
    diffs: list[_Diff] = Field(default_factory=list)
    commits: list[_Commit] = Field(default_factory=list)


def gitlab_client() -> httpx.Client:
    return httpx.Client(base_url=API, timeout=20, follow_redirects=False)


def read_on_gitlab(client: httpx.Client, where: Where) -> LinkContent | None:
    project = f"projects/{quote(where.project, safe='')}"
    if where.kind == Kind.PULL_REQUEST:
        return _merge_request(client, project, where.number or 0)
    ref = where.ref or "HEAD"
    path = where.path if where.kind == Kind.FILE else _readme(client, project, where)
    if path is None:
        return None
    found = client.get(
        f"{project}/repository/files/{quote(path, safe='')}/raw", params={"ref": ref}
    )
    if found.status_code != OK:
        return None
    commits = _json(
        client.get(
            f"{project}/repository/commits",
            params={"ref_name": ref, "path": path, "per_page": 1},
        )
    )
    last = _Listing.model_validate({"commits": commits or []}).commits
    return cut(found.content.decode("utf-8"), last[0].committed_date if last else None)


def _readme(client: httpx.Client, project: str, where: Where) -> str | None:
    params: dict[str, str] = {"ref": where.ref or "HEAD"}
    if where.path:
        params["path"] = where.path
    listed = _json(client.get(f"{project}/repository/tree", params=params))
    entries = _Listing.model_validate({"entries": listed or []}).entries
    return next(
        (
            e.path
            for e in entries
            if e.type == "blob" and e.name.lower().startswith(README)
        ),
        None,
    )


def _merge_request(
    client: httpx.Client, project: str, number: int
) -> LinkContent | None:
    found = _json(client.get(f"{project}/merge_requests/{number}"))
    diffs = _json(
        client.get(f"{project}/merge_requests/{number}/diffs", params={"per_page": 100})
    )
    if found is None or diffs is None:
        return None
    merge_request = _MergeRequest.model_validate(found)
    changes = _Listing.model_validate({"diffs": diffs}).diffs
    head = _json(
        client.get(f"{project}/repository/commits/{quote(merge_request.sha, safe='')}")
    )
    text = pull_request_text(
        number,
        merge_request.title,
        merge_request.description or "",
        [(change.new_path, change.diff) for change in changes],
    )
    return cut(
        text, None if head is None else _Commit.model_validate(head).committed_date
    )


def _json(response: httpx.Response) -> Any:
    return response.json() if response.status_code == OK else None
