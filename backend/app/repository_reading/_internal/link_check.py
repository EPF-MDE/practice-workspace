from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from urllib.parse import quote, unquote

from pydantic import BaseModel

from app.roster import Repository

from ..github import GitHubError
from ..link_check import LinkCheck, LinkVerification
from ..reading import StudentToRead
from .cached_github import _CachedGitHub, _fingerprint

_ON_GITHUB = re.compile(
    r"^https://(?:www\.)?github\.com/(?P<owner>[\w.-]+)/(?P<name>[\w.-]+)"
    r"/(?P<kind>blob|tree|commit|pull)/(?P<rest>[^?#]+)",
    re.IGNORECASE,
)


class _Kind(StrEnum):
    BLOB = "blob"
    TREE = "tree"
    COMMIT = "commit"
    PULL = "pull"


@dataclass(frozen=True)
class _LinkedWork:
    kind: _Kind
    rest: str


class _Author(BaseModel):
    login: str


class _Committer(BaseModel):
    date: datetime


class _CommitDetail(BaseModel):
    committer: _Committer


class _Commit(BaseModel):
    sha: str
    author: _Author | None = None
    commit: _CommitDetail


class _Head(BaseModel):
    sha: str


class _Pull(BaseModel):
    head: _Head


class _Branch(BaseModel):
    name: str


@dataclass(frozen=True)
class _Found:
    last_commit: _Commit
    fingerprint: str | None = None
    path: str = ""


def _verified_if(holds: bool) -> LinkVerification:
    return LinkVerification.VERIFIED if holds else LinkVerification.NOT_VERIFIED


def linked_work(link: str, student: StudentToRead) -> _LinkedWork | None:
    m = _ON_GITHUB.match(link.strip())
    if m is None:
        return None
    name = m["name"].removesuffix(".git")
    if f"{m['owner']}/{name}".lower() != student.evidence_project.lower():
        return None
    return _LinkedWork(_Kind(m["kind"].lower()), unquote(m["rest"]).strip("/"))


class LinkChecks:
    def __init__(
        self, github: _CachedGitHub, student: StudentToRead, reading_day: datetime
    ):
        self._github = github
        self._student = student
        self._reading_day = reading_day
        self._branches: list[str] | None = None

    def check(self, links: Mapping[str, str]) -> list[LinkCheck]:
        return [self._check(point, link) for point, link in links.items()]

    def _check(self, point: str, link: str) -> LinkCheck:
        work = linked_work(link, self._student)
        if work is None:
            return LinkCheck.not_verified(point, link)
        found = self._found(work)
        if found is None:
            return LinkCheck.not_verified(point, link).model_copy(
                update={"on_the_evidence_project": LinkVerification.VERIFIED}
            )
        commit = found.last_commit
        return LinkCheck(
            point=point,
            link=link,
            exists=LinkVerification.VERIFIED,
            on_the_evidence_project=LinkVerification.VERIFIED,
            own_work=_verified_if(self._own_work(found)),
            before_the_reading_day=_verified_if(
                commit.commit.committer.date < self._reading_day
            ),
        )

    def _found(self, work: _LinkedWork) -> _Found | None:
        match work.kind:
            case _Kind.COMMIT:
                return self._at_a_commit(work.rest.split("/", 1)[0])
            case _Kind.PULL:
                return self._pull(work.rest.split("/", 1)[0])
            case _Kind.BLOB | _Kind.TREE:
                return self._at_a_ref(work.rest)

    def _at_a_commit(self, ref: str) -> _Found | None:
        commit = self._commit(ref)
        return None if commit is None else _Found(commit)

    def _commit(self, ref: str) -> _Commit | None:
        r = self._github.get(f"repos/{self._project}/commits/{quote(ref)}")
        if r.status in (404, 422):
            return None
        self._answered(r.status, "commits")
        return _Commit.model_validate(r.body)

    def _pull(self, number: str) -> _Found | None:
        if not number.isdigit():
            return None
        r = self._github.get(f"repos/{self._project}/pulls/{number}")
        if r.status == 404:
            return None
        self._answered(r.status, "pulls")
        return self._at_a_commit(_Pull.model_validate(r.body).head.sha)

    def _at_a_ref(self, rest: str) -> _Found | None:
        ref, path = self._split(rest)
        if not path:
            return self._at_a_commit(ref)
        contents = self._github.contents(self._project, ref, path)
        if contents.status == 404:
            return None
        r = self._github.get(
            f"repos/{self._project}/commits?sha={quote(ref)}"
            f"&path={quote(path)}&per_page=1"
        )
        self._answered(r.status, "commits")
        if not isinstance(r.body, list) or not r.body:
            return None
        return _Found(_Commit.model_validate(r.body[0]), _fingerprint(contents), path)

    def _split(self, rest: str) -> tuple[str, str]:
        named = [
            b for b in self._branch_names() if rest == b or rest.startswith(b + "/")
        ]
        ref = max(named, key=len) if named else rest.split("/", 1)[0]
        return ref, rest[len(ref) :].strip("/")

    def _branch_names(self) -> list[str]:
        if self._branches is None:
            self._branches = [
                _Branch.model_validate(b).name
                for b in self._github.get_all(
                    f"repos/{self._project}/branches?per_page=100"
                )
            ]
        return self._branches

    def _own_work(self, found: _Found) -> bool:
        author = found.last_commit.author
        if author is None or author.login.lower() != self._student.login.lower():
            return False
        return found.fingerprint is None or (
            found.fingerprint not in self._on_course_branches(found.path)
        )

    def _on_course_branches(self, path: str) -> set[str | None]:
        upstream = self._student.upstream
        if upstream is None:
            return set()
        heads = self._github.upstream_branches(upstream, self._student.course_branches)
        return {self._github.fingerprint(upstream, sha, path) for sha in heads.values()}

    @property
    def _project(self) -> Repository:
        return self._student.evidence_project

    def _answered(self, status: int, what: str) -> None:
        if status != 200:
            raise GitHubError(f"GET repos/{self._project}/{what}: {status}", status)
