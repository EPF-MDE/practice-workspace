from __future__ import annotations

import base64
from datetime import datetime
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field

from app.repository_reading import GitHub

from .content import LinkContent, cut, pull_request_text
from .where import Kind, Where

OK = 200


class _Read(BaseModel):
    model_config = ConfigDict(extra="ignore")


class _File(_Read):
    type: str
    path: str
    encoding: str
    content: str

    @property
    def text(self) -> str:
        if self.type != "file" or self.encoding != "base64":
            raise ValueError("not a file's content")
        return base64.b64decode(self.content).decode("utf-8")


class _Head(_Read):
    sha: str


class _PullRequest(_Read):
    title: str
    body: str | None = None
    head: _Head


class _Change(_Read):
    filename: str
    patch: str = ""


class _Committer(_Read):
    date: datetime


class _GitCommit(_Read):
    committer: _Committer


class _Commit(_Read):
    commit: _GitCommit


class _Changes(_Read):
    changes: list[_Change] = Field(default_factory=list)


class _Commits(_Read):
    commits: list[_Commit] = Field(default_factory=list)


def read_on_github(github: GitHub, where: Where) -> LinkContent | None:
    repository = f"repos/{where.project}"
    if where.kind == Kind.PULL_REQUEST:
        return _pull_request(github, repository, where.number or 0)
    if where.kind == Kind.FILE:
        asked = f"{repository}/contents/{quote(where.path)}"
    else:
        asked = f"{repository}/readme/{quote(where.path)}".rstrip("/")
    ref = f"?ref={quote(where.ref, safe='')}" if where.ref else ""
    found = github.get(asked + ref)
    if found.status != OK:
        return None
    file = _File.model_validate(found.body)
    return cut(file.text, _last_change(github, repository, file.path, where.ref))


def _pull_request(github: GitHub, repository: str, number: int) -> LinkContent | None:
    found = github.get(f"{repository}/pulls/{number}")
    changed = github.get(f"{repository}/pulls/{number}/files?per_page=100")
    if found.status != OK or changed.status != OK:
        return None
    pull = _PullRequest.model_validate(found.body)
    changes = _Changes.model_validate({"changes": changed.body}).changes
    head = github.get(f"{repository}/commits/{quote(pull.head.sha, safe='')}")
    text = pull_request_text(
        number,
        pull.title,
        pull.body or "",
        [(change.filename, change.patch) for change in changes],
    )
    changed_at = (
        _Commit.model_validate(head.body).commit.committer.date
        if head.status == OK
        else None
    )
    return cut(text, changed_at)


def _last_change(
    github: GitHub, repository: str, path: str, ref: str | None
) -> datetime | None:
    on = f"&sha={quote(ref, safe='')}" if ref else ""
    found = github.get(f"{repository}/commits?path={quote(path)}&per_page=1{on}")
    if found.status != OK:
        return None
    commits = _Commits.model_validate({"commits": found.body}).commits
    return commits[0].commit.committer.date if commits else None
