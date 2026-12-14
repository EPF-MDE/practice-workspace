from __future__ import annotations

import base64
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, NamedTuple
from urllib.parse import quote

from pydantic import BaseModel

from app.course import CourseBranches
from app.roster import Repository

from ..github import GitHub, GitHubError, Response
from ..reading import StudentToRead
from .rules import UPSTREAM_TTL


class _Upstream(BaseModel):
    default_branch: str


class _Entry(BaseModel):
    name: str = ""
    sha: str


def _fingerprint(r: Response) -> str | None:
    if r.status != 200:
        return None
    if isinstance(r.body, dict):
        return _Entry.model_validate(r.body).sha
    if isinstance(r.body, list):
        entries = (_Entry.model_validate(e) for e in r.body)
        return " ".join(sorted(f"{e.name}:{e.sha}" for e in entries))
    return None


class _ComparisonKey(NamedTuple):
    repository: Repository
    base: str
    head: str


@dataclass(frozen=True)
class _BranchHeadsAsked:
    asked_at: float
    shas: dict[str, str]


class _CachedGitHub:
    def __init__(self, github: GitHub):
        self._github = github
        self._comparisons: dict[_ComparisonKey, dict[str, Any] | None] = {}
        self._fingerprints: dict[tuple[Repository, str, str], str | None] = {}
        self._upstream: dict[tuple[Repository, CourseBranches], _BranchHeadsAsked] = {}
        self._calls = threading.local()

    def calls(self) -> int:
        count: int = getattr(self._calls, "count", 0)
        return count

    def get(self, path: str) -> Response:
        self._calls.count = self.calls() + 1
        return self._github.get(path)

    def get_all(self, path: str) -> list[Any]:
        items: list[Any] = []
        next_path: str | None = path
        while next_path:
            r = self.get(next_path)
            if r.status != 200:
                raise GitHubError(f"GET {next_path}: {r.status}", r.status)
            items.extend(r.body)
            next_path = r.next_page
        return items

    def list_refs(
        self, student: StudentToRead
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        return (
            self.get_all(f"repos/{student.evidence_project}/branches?per_page=100"),
            self.get_all(
                f"repos/{student.evidence_project}/pulls?state=all&per_page=100"
            ),
        )

    def upstream_branches(
        self, upstream: Repository, course_branches: CourseBranches
    ) -> dict[str, str]:
        key = (upstream, course_branches)
        cached = self._upstream.get(key)
        if cached and time.monotonic() - cached.asked_at < UPSTREAM_TTL:
            return cached.shas
        is_a_course_branch = self._course_branch_test(upstream, course_branches)
        branches = self.get_all(f"repos/{upstream}/branches?per_page=100")
        course = {
            b["name"]: b["commit"]["sha"]
            for b in branches
            if is_a_course_branch(b["name"])
        }
        self._upstream[key] = _BranchHeadsAsked(time.monotonic(), course)
        return course

    def _course_branch_test(
        self, upstream: Repository, course_branches: CourseBranches
    ) -> Callable[[str], bool]:
        prefix = course_branches.prefix
        if prefix is not None:
            return lambda name: name.startswith(prefix)
        r = self.get(f"repos/{upstream}")
        if r.status != 200:
            raise GitHubError(f"GET repos/{upstream}: {r.status}", r.status)
        default_branch = _Upstream.model_validate(r.body).default_branch
        return lambda name: name == default_branch

    def compare(
        self, repository: Repository, base: str, head: str
    ) -> dict[str, Any] | None:
        key = _ComparisonKey(repository, base, head)
        if key not in self._comparisons:
            r = self.get(f"repos/{repository}/compare/{base}...{head}?per_page=100")
            self._comparisons[key] = r.body if r.status == 200 else None
        return self._comparisons[key]

    def fingerprint(self, repository: Repository, sha: str, path: str) -> str | None:
        key = (repository, sha, path)
        if key not in self._fingerprints:
            self._fingerprints[key] = _fingerprint(self.contents(repository, sha, path))
        return self._fingerprints[key]

    def contents(self, repository: Repository, ref: str, path: str) -> Response:
        r = self.get(f"repos/{repository}/contents/{quote(path)}?ref={quote(ref)}")
        if r.status not in (200, 404):
            raise GitHubError(f"GET repos/{repository}/contents: {r.status}", r.status)
        return r

    def file_at(self, repository: Repository, sha: str, path: str) -> str | None:
        r = self.get(f"repos/{repository}/contents/{quote(path)}?ref={sha}")
        if r.status != 200 or not isinstance(r.body, dict) or "content" not in r.body:
            return None
        return base64.b64decode(r.body["content"]).decode("utf-8", "replace")
