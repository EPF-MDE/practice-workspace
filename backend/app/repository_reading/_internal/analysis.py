from __future__ import annotations

import math
from typing import Any

from pydantic import BaseModel

from ..reading import ChangedFile
from .ref_analysis import UNREADABLE, HowRead, RefAnalysis
from .rules import (
    IDENTITY,
    LOCKFILES,
    _date,
)
from .state import _ReadingState


class _TreeEntry(BaseModel):
    path: str
    type: str


class _Tree(BaseModel):
    tree: list[_TreeEntry]


class _Committer(BaseModel):
    date: str


class _Commit(BaseModel):
    committer: _Committer


class _Analysis(_ReadingState):
    def _analysis_of(
        self, sha: str, reusable: dict[str, RefAnalysis], on_default_branch: bool
    ) -> RefAnalysis:
        a = reusable.get(sha) or self._analyse(sha)
        if on_default_branch and not a.read_as_default_branch:
            a = a.model_copy(
                update={
                    "read_as_default_branch": True,
                    "fallback": self._fallback_on(sha),
                    "default_branch_workflows": self._all_workflows(sha),
                }
            )
        unread = {
            path: w
            for path in a.workflow_paths
            if path not in a.workflows and (w := self._workflow(sha, path))
        }
        if unread:
            a = a.model_copy(
                update={"changed_workflows": {**a.changed_workflows, **unread}}
            )
        return a

    def _analyse(self, sha: str) -> RefAnalysis:
        same = sorted(name for name, usha in self.upstream.items() if usha == sha)
        if same:
            return RefAnalysis(read=HowRead.AGAINST_UPSTREAM, closest=same[0])
        comparisons = {}
        for name, usha in self.upstream.items():
            c = self.github.compare(self.s.evidence_project, usha, sha)
            if c is not None:
                comparisons[name] = c
        if not comparisons:
            return UNREADABLE if self.linked_to_upstream else self._own_history(sha)
        contained = sorted(n for n, c in comparisons.items() if c["ahead_by"] == 0)
        if contained:
            return RefAnalysis(read=HowRead.AGAINST_UPSTREAM, closest=contained[0])

        def counted(c: dict[str, Any]) -> dict[str, dict[str, Any]]:
            return {
                f["filename"]: f
                for f in c.get("files", [])
                if f["filename"].rsplit("/", 1)[-1] not in LOCKFILES
            }

        per = {n: counted(c) for n, c in comparisons.items()}
        closest = min(
            per, key=lambda n: (sum(f["changes"] for f in per[n].values()), n)
        )
        files = []
        for path, _f in sorted(per[closest].items()):
            best = min(
                (per[n].get(path) for n in per),
                key=lambda g: -1 if g is None else g["changes"],
            )
            if best is None or best["changes"] == 0:
                continue
            files.append(
                {
                    "path": path,
                    "additions": best["additions"],
                    "changes": best["changes"],
                    "patch": best.get("patch") or "",
                }
            )
        c = comparisons[closest]
        added = [
            line
            for f in files
            for line in f["patch"].splitlines()
            if line.startswith("+")
        ]
        return RefAnalysis(
            read=HowRead.AGAINST_UPSTREAM,
            closest=closest,
            files=tuple(
                ChangedFile(
                    path=f["path"], additions=f["additions"], changes=f["changes"]
                )
                for f in files
            ),
            lines_added=sum(f["additions"] for f in files),
            last_change=self._last_change(c, sha, self.upstream[closest]),
            link=c.get("html_url"),
            errors_with_identity=self._errors_with_identity(files, added),
        )

    def _errors_with_identity(
        self, files: list[dict[str, Any]], added: list[str]
    ) -> dict[str, tuple[str, ...]]:
        if not any(IDENTITY.search(line) for line in added):
            return {}
        with_identity = tuple(f["path"] for f in files if IDENTITY.search(f["patch"]))
        return {
            tool: with_identity
            for tool in self.tools
            if any(tool.lower() in line.lower() for line in added)
        }

    def _own_history(self, sha: str) -> RefAnalysis:
        repo = self.s.evidence_project
        tree = self.github.get(f"repos/{repo}/git/trees/{sha}?recursive=1")
        commit = self.github.get(f"repos/{repo}/git/commits/{sha}")
        if tree.status != 200 or commit.status != 200:
            return UNREADABLE
        paths = sorted(
            e.path
            for e in _Tree.model_validate(tree.body).tree
            if e.type == "blob" and e.path.rsplit("/", 1)[-1] not in LOCKFILES
        )
        committed = _Commit.model_validate(commit.body).committer.date
        return RefAnalysis(
            read=HowRead.OWN_HISTORY,
            files=tuple(ChangedFile(path=path) for path in paths),
            last_change=_date(committed),
            link=f"https://github.com/{repo}/tree/{sha}",
        )

    def _last_change(self, c: dict[str, Any], sha: str, base: str) -> str | None:
        commits = c.get("commits", [])
        if c.get("ahead_by", 0) > len(commits):
            last_page = math.ceil(c["ahead_by"] / 100)
            r = self.github.get(
                f"repos/{self.s.evidence_project}/compare/{base}...{sha}?per_page=100&page={last_page}"
            )
            if r.status == 200:
                commits = r.body.get("commits", []) or commits
        if not commits:
            return None
        return _date(commits[-1]["commit"]["committer"]["date"])

    def _fallback_on(self, sha: str) -> str | None:
        upstream = self.s.upstream
        if upstream is None:
            return None
        chain = self.s.course_branches.fallbacks
        for i in range(len(chain) - 1, 0, -1):
            name, parent = chain[i], chain[i - 1]
            if name not in self.upstream or parent not in self.upstream:
                continue
            c = self.github.compare(self.s.evidence_project, self.upstream[name], sha)
            if c is None:
                continue
            if c["behind_by"] == 0:
                return name
            mb = (c.get("merge_base_commit") or {}).get("sha")
            if not mb:
                continue
            p = self.github.compare(upstream, self.upstream[parent], mb)
            if p is not None and p["ahead_by"] > 0:
                return name
        return None
