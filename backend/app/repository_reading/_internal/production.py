from __future__ import annotations

from typing import Any

from ..reading import Credit, Fact, PointId
from .rules import FIX_PR, _date, errors_with_identity, identity_lost
from .state import _ReadingState

_MOST_FILES_A_GITHUB_COMPARE_LISTS = 300


class _ProductionReadings(_ReadingState):
    def _error_identity(self, point: PointId, tool: str) -> list[Fact]:
        return self._students_error_identity(
            point, tool
        ) or self._error_identity_received(point, tool)

    def _students_error_identity(self, point: PointId, tool: str) -> list[Fact]:
        for sha in sorted(
            self.analyses, key=lambda sha: (sha != self.default_sha, sha)
        ):
            files = self.analyses[sha].errors_with_identity.get(tool)
            if files is not None:
                return [
                    Fact(
                        point=point,
                        text="Your code on "
                        f"{', '.join(self.ref_names.get(sha, [])[:3])} "
                        f"sends errors to {tool} with an identity "
                        f"({', '.join(f'`{p}`' for p in files[:3])}).",
                        link=self.analyses[sha].link,
                        detail={"files": list(files), "tool": tool},
                    )
                ]
        return []

    def _error_identity_received(self, point: PointId, tool: str) -> list[Fact]:
        a = self.analyses.get(self.default_sha) if self.default_sha else None
        branch = a and (a.fallback or a.closest)
        if not branch or branch not in self.upstream:
            return []
        kept = self._received_unchanged(branch, tool)
        if not kept:
            return []
        return [
            Fact(
                point=point,
                text=f"The course's branch `{branch}`, which `{self.default}` "
                f"is built on, sends errors to {tool} with an identity "
                f"({', '.join(f'`{p}`' for p in kept[:3])}).",
                credited_to=Credit(branch),
                link=f"https://github.com/{self.s.upstream}/tree/{branch}",
                detail={"files": kept, "tool": tool},
            )
        ]

    def _received_unchanged(self, branch: str, tool: str) -> list[str]:
        since_branch = self._students_changes_since(branch)
        if since_branch is None:
            return []
        students_files = since_branch.get("files", [])
        if len(students_files) >= _MOST_FILES_A_GITHUB_COMPARE_LISTS:
            return []
        merge_base_commit = since_branch.get("merge_base_commit") or {}
        merge_base = merge_base_commit.get("sha") or self.upstream[branch]
        changed = {
            path
            for f in students_files
            for path in (f["filename"], f.get("previous_filename"))
            if path and (identity_lost(f) or f.get("status") == "renamed")
        }
        return [
            path
            for path in self._sent_by_course_branch(branch, merge_base, tool)
            if path not in changed
        ]

    def _sent_by_course_branch(
        self, branch: str, head: str, tool: str
    ) -> tuple[str, ...]:
        added = self._added_by_course_branch(branch, head)
        return errors_with_identity(added, [tool]).get(tool, ())

    def _students_changes_since(self, branch: str) -> dict[str, Any] | None:
        base = self.upstream[branch]
        if base == self.default_sha:
            return {"files": [], "merge_base_commit": {"sha": base}}
        if self.default_sha is None:
            return None
        return self.github.compare(self.s.evidence_project, base, self.default_sha)

    def _added_by_course_branch(self, branch: str, head: str) -> dict[str, str]:
        first = next(iter(self.s.course_branches.fallbacks), None)
        if (
            self.s.upstream is None
            or first is None
            or branch == first
            or first not in self.upstream
        ):
            return {}
        c = self.github.compare(self.s.upstream, self.upstream[first], head)
        if c is None:
            return {}
        return {f["filename"]: f.get("patch") or "" for f in c.get("files", [])}

    def _fix_in_production(self, point: PointId, environment: str) -> list[Fact]:
        latest = self.last_deployment_to(environment)
        if not latest:
            return []
        found = []
        for p in sorted(self.pull_list, key=lambda p: p["number"]):
            merged, sha = p.get("merged_at"), p.get("merge_commit_sha")
            if not merged or not sha or merged > latest["created_at"]:
                continue
            if not (
                FIX_PR.search(p.get("title") or "") or FIX_PR.search(p["head"]["ref"])
            ):
                continue
            c = (
                self.github.compare(self.s.evidence_project, sha, latest["sha"])
                if sha != latest["sha"]
                else {"behind_by": 0}
            )
            if c is not None and c["behind_by"] == 0:
                found.append(
                    Fact(
                        point=point,
                        text=f"Pull request #{p['number']} “{p['title']}” "
                        f"went through your pipeline to {environment} "
                        f"(deployed on {_date(latest['created_at'])}).",
                        link=p.get("html_url"),
                        detail={
                            "pull_request": p["number"],
                            "deployment_sha": latest["sha"],
                        },
                    )
                )
        return found
