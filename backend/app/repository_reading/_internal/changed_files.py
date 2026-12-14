from __future__ import annotations

from dataclasses import replace
from typing import Any

from ..reading import Fact
from .ref_analysis import HowRead, RefAnalysis
from .rules import (
    _plural,
)
from .state import _ReadingState


class _ChangedFiles(_ReadingState):
    def _changed_files(self, branches_by_name: dict[str, str]) -> list[Fact]:
        found = []
        ordered = sorted(
            self.branch_list, key=lambda b: (b["name"] != self.default, b["name"])
        )
        for b in ordered:
            a = self.analyses[b["commit"]["sha"]]
            if a.files:
                found.append(
                    self._changed_files_fact(a, f"`{b['name']}`", {"branch": b["name"]})
                )
        branch_shas = set(branches_by_name.values())
        for p in sorted(self.pull_list, key=lambda p: p["number"]):
            sha = p["head"]["sha"]
            a = self.analyses[sha]
            if not a.files or sha in branch_shas:
                continue
            deleted = p["head"]["ref"] not in branches_by_name
            where = f"pull request #{p['number']}" + (
                " (its branch was deleted)" if deleted else ""
            )
            fact = self._changed_files_fact(
                a, where, {"pull_request": p["number"], "branch_deleted": deleted}
            )
            found.append(replace(fact, link=p.get("html_url") or fact.link))
        return found

    def _changed_files_fact(
        self, a: RefAnalysis, where: str, ref: dict[str, Any]
    ) -> Fact:
        n = len(a.files)
        text = (
            f"{where} holds {_plural(n, 'file')} of its own history, none from the "
            f"course's code; last change on {a.last_change}."
            if a.read is HowRead.OWN_HISTORY
            else f"{where} changes {_plural(n, 'file')} beyond `{a.closest}`, "
            f"{_plural(a.lines_added or 0, 'line')} added; "
            f"last change on {a.last_change}."
        )
        return Fact(
            point=None,
            text=text,
            link=a.link,
            detail={
                **ref,
                "closest": a.closest,
                "files": [f.model_dump(exclude_none=True) for f in a.files],
                "lines_added": a.lines_added,
                "last_change": a.last_change,
            },
        )
