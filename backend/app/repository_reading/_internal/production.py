from __future__ import annotations

from ..reading import Fact, PointId
from .rules import FIX_PR, _date
from .state import _ReadingState


class _ProductionReadings(_ReadingState):
    def _error_identity(self, point: PointId, tool: str) -> list[Fact]:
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
