from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from functools import cached_property
from typing import Any

import yaml

from app.content import ReadingName

from ..reading import (
    RepositoryReading,
    StudentToRead,
)
from .cached_github import _CachedGitHub
from .ref_analysis import Job, RefAnalysis, Workflow
from .rules import RUNS_PAGES


class _ReadingState:
    default: str
    linked_to_upstream: bool
    ref_names: dict[str, list[str]]
    upstream: dict[str, str]
    analyses: dict[str, RefAnalysis]
    branch_list: list[dict[str, Any]]
    pull_list: list[dict[str, Any]]
    default_sha: str | None

    def __init__(
        self,
        github: _CachedGitHub,
        now: Callable[[], datetime],
        student: StudentToRead,
        previous: RepositoryReading | None,
    ):
        self.github = github
        self.now = now
        self.s = student
        self.previous = previous

    @cached_property
    def tools(self) -> list[str]:
        return sorted(
            {
                r.parameters["tool"]
                for points in self.s.points.values()
                for r in points.values()
                if r.name is ReadingName.ERROR_IDENTITY
            }
        )

    @cached_property
    def runs(self) -> list[dict[str, Any]]:
        runs: list[dict[str, Any]] = []
        path: str | None = f"repos/{self.s.evidence_project}/actions/runs?per_page=100"
        for _ in range(RUNS_PAGES):
            if not path:
                break
            r = self.github.get(path)
            if r.status != 200:
                break
            runs.extend(r.body.get("workflow_runs", []))
            path = r.next_page
        return sorted(runs, key=lambda x: x["created_at"], reverse=True)

    @cached_property
    def deployments(self) -> list[dict[str, Any]]:
        r = self.github.get(f"repos/{self.s.evidence_project}/deployments?per_page=100")
        return r.body if r.status == 200 and isinstance(r.body, list) else []

    def last_deployment_to(self, environment: str) -> dict[str, Any] | None:
        return next(
            (
                d
                for d in self.deployments
                if d.get("environment", "").lower() == environment.lower()
            ),
            None,
        )

    def _workflow(self, sha: str, path: str) -> Workflow | None:
        text = self.github.file_at(self.s.evidence_project, sha, path)
        if text is None:
            return None
        try:
            doc = yaml.safe_load(text) or {}
        except yaml.YAMLError:
            return Workflow(jobs={})
        jobs = doc.get("jobs") or {} if isinstance(doc, dict) else {}
        return Workflow(
            jobs={
                str(job_id): _job(job if isinstance(job, dict) else {})
                for job_id, job in jobs.items()
            }
        )

    def _all_workflows(self, sha: str) -> dict[str, Workflow]:
        r = self.github.get(
            f"repos/{self.s.evidence_project}/contents/.github/workflows?ref={sha}"
        )
        if r.status != 200 or not isinstance(r.body, list):
            return {}
        out = {}
        for entry in r.body:
            if entry.get("type") == "file" and entry["name"].endswith(
                (".yml", ".yaml")
            ):
                w = self._workflow(sha, entry["path"])
                if w is not None:
                    out[entry["path"]] = w
        return out


def _job(job: dict[str, Any]) -> Job:
    needs = job.get("needs") or []
    name = job.get("name")
    return Job(
        name=name if isinstance(name, str) else None,
        needs=tuple(str(n) for n in ([needs] if isinstance(needs, str) else needs)),
    )
