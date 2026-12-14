from __future__ import annotations

from collections.abc import Mapping

from pydantic import BaseModel

from app.content import ENVIRONMENTS_SEPARATOR, NamedReading, ReadingName
from app.course import COMPETENCIES

from ..github import GitHubError
from ..reading import (
    CompetencyReading,
    Fact,
    PointId,
    RepositoryReading,
)
from .analysis import _Analysis
from .changed_files import _ChangedFiles
from .pipeline import _PipelineReadings
from .production import _ProductionReadings
from .ref_analysis import RefAnalysis
from .rules import (
    _ref_shas,
)


class _Source(BaseModel):
    full_name: str


class _Repository(BaseModel):
    default_branch: str
    source: _Source | None = None


class _Reading(_Analysis, _ChangedFiles, _PipelineReadings, _ProductionReadings):
    def run(self) -> RepositoryReading:
        s = self.s
        repo = self.github.get(f"repos/{s.evidence_project}")
        if repo.status != 200:
            raise GitHubError(
                f"GET repos/{s.evidence_project}: {repo.status}", repo.status
            )
        answer = _Repository.model_validate(repo.body)
        self.default = answer.default_branch
        self.linked_to_upstream = (
            answer.source is not None
            and s.upstream is not None
            and answer.source.full_name.lower() == s.upstream.lower()
        )
        self.branch_list, self.pull_list = self.github.list_refs(s)
        branches_by_name, pulls_by_number = _ref_shas(self.branch_list, self.pull_list)
        self.ref_names = {}
        for b in self.branch_list:
            self.ref_names.setdefault(b["commit"]["sha"], []).append(f"`{b['name']}`")
        for p in self.pull_list:
            self.ref_names.setdefault(p["head"]["sha"], []).append(
                f"pull request #{p['number']}"
            )
        self.upstream = (
            self.github.upstream_branches(s.upstream, s.course_branches)
            if s.upstream
            else {}
        )
        reusable = self._reusable_analyses()
        self.default_sha = branches_by_name.get(self.default)
        self.analyses = {
            sha: self._analysis_of(sha, reusable, sha == self.default_sha)
            for sha in {*branches_by_name.values(), *pulls_by_number.values()}
        }
        changed_files = self._changed_files(branches_by_name)

        now = self.now()
        return RepositoryReading(
            student=s,
            default_branch=self.default,
            facts_computed_at=now,
            last_checked_at=now,
            branches_read=len(self.branch_list),
            pull_requests_read=len(self.pull_list),
            empty=not changed_files,
            competencies={
                c: self._competency(c, s.points.get(c, {})) for c in COMPETENCIES
            },
            refs={
                "branches": branches_by_name,
                "pulls": pulls_by_number,
                "analyses": {sha: a.to_dict() for sha, a in self.analyses.items()},
            },
            upstream_shas=self.upstream,
            changed_files=changed_files,
            made_for=s.points,
        )

    def _competency(
        self, competency: str, points: Mapping[str, NamedReading]
    ) -> CompetencyReading:
        facts: list[Fact] = []
        nothing_found: list[PointId] = []
        not_visible: list[PointId] = []
        for id, named in points.items():
            point = PointId(id)
            if named.name is ReadingName.DECLARED_LINK:
                not_visible.append(point)
                continue
            found = self._facts(point, named)
            facts += found
            if not found:
                nothing_found.append(point)
        return CompetencyReading(competency, facts, nothing_found, not_visible)

    def _facts(self, point: PointId, named: NamedReading) -> list[Fact]:
        given = named.parameters
        match named.name:
            case ReadingName.JOB_PRESENT:
                return self._job_present(point, given["job"])
            case ReadingName.RED_THEN_GREEN:
                return self._red_then_green(point)
            case ReadingName.MERGE_RULE:
                return self._merge_rule(point)
            case ReadingName.DEPLOY_AFTER_TESTS:
                return self._deploy_after_tests(point, given["deploy"], given["tests"])
            case ReadingName.ENVIRONMENTS:
                return self._environments(
                    point,
                    [
                        name.strip()
                        for name in given["environments"].split(ENVIRONMENTS_SEPARATOR)
                        if name.strip()
                    ],
                )
            case ReadingName.ERROR_IDENTITY:
                return self._error_identity(point, given["tool"])
            case ReadingName.FIX_IN_PRODUCTION:
                return self._fix_in_production(point, given["environment"])
            case ReadingName.DECLARED_LINK:
                return []

    def _reusable_analyses(self) -> dict[str, RefAnalysis]:
        if (
            not self.previous
            or self.previous.upstream_shas != self.upstream
            or not self.previous.made_for_the_points_of(self.s)
        ):
            return {}
        stored = self.previous.refs.get("analyses", {})
        return {
            sha: a
            for sha, d in stored.items()
            if (a := RefAnalysis.from_dict(d)) is not None
        }
