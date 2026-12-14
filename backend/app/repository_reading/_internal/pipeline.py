from __future__ import annotations

from typing import Any
from urllib.parse import quote

from ..reading import Fact, PointId
from .rules import _date
from .state import _ReadingState


class _PipelineReadings(_ReadingState):
    def _red_then_green(self, point: PointId) -> list[Fact]:
        found = []
        for p in sorted(self.pull_list, key=lambda p: p["number"]):
            until = p.get("closed_at") or "9999"
            mine = sorted(
                (
                    x
                    for x in self.runs
                    if (
                        x["head_branch"] == p["head"]["ref"]
                        or p["number"]
                        in [q["number"] for q in x.get("pull_requests", [])]
                    )
                    and x["created_at"] <= until
                ),
                key=lambda x: x["created_at"],
            )
            red = next(
                (i for i, x in enumerate(mine) if x["conclusion"] == "failure"), None
            )
            green_after = red is not None and any(
                x["conclusion"] == "success" for x in mine[red + 1 :]
            )
            rerun_green = any(
                x["conclusion"] == "success" and (x.get("run_attempt") or 1) > 1
                for x in mine
            )
            if green_after or rerun_green:
                found.append(
                    Fact(
                        point=point,
                        text=f"Pull request #{p['number']} “{p['title']}”: "
                        "its check went red, then green.",
                        link=p.get("html_url"),
                        detail={
                            "pull_request": p["number"],
                            "runs": [x["html_url"] for x in mine],
                        },
                    )
                )
        return found

    def _job_present(self, point: PointId, job: str) -> list[Fact]:
        a = self.analyses.get(self.default_sha) if self.default_sha else None
        if not a:
            return []
        for path, w in a.default_branch_workflows.items():
            if any(j.named(job_id, job) for job_id, j in w.jobs.items()):
                return [
                    Fact(
                        point=point,
                        text=f"The job `{job}` runs from `{path}` on `{self.default}`.",
                        credited_to=a.credit_for(path),
                        link=f"https://github.com/{self.s.evidence_project}/blob/{self.default}/{path}",
                        detail={"workflow": path, "job": job},
                    )
                ]
        return []

    def _merge_rule(self, point: PointId) -> list[Fact]:
        r = self.github.get(
            f"repos/{self.s.evidence_project}/rules/branches/"
            f"{quote(self.default, safe='')}"
        )
        rules = r.body if r.status == 200 and isinstance(r.body, list) else []
        checks = sorted(
            {
                c["context"]
                for rule in rules
                if rule.get("type") == "required_status_checks"
                for c in rule.get("parameters", {}).get("required_status_checks", [])
            }
        )
        kinds = sorted({rule["type"] for rule in rules})
        source = "ruleset"
        protected = any(
            b["name"] == self.default and b.get("protected") for b in self.branch_list
        )
        if not rules and protected:
            b = self.github.get(
                f"repos/{self.s.evidence_project}/branches/"
                f"{quote(self.default, safe='')}"
            )
            protection = (
                (b.body or {}).get("protection") or {} if b.status == 200 else {}
            )
            checks = sorted(
                (protection.get("required_status_checks") or {}).get("contexts") or []
            )
            kinds = ["required_status_checks"] if checks else ["protected"]
            source = "branch protection"
        if not kinds:
            return []
        others = [k.replace("_", " ") for k in kinds if k != "required_status_checks"]
        text = f"The {source} on `{self.default}` "
        text += (
            ("requires " + " and ".join(f"`{c}`" for c in checks))
            if checks
            else "requires no check"
        )
        text += f"; other rules: {', '.join(others)}." if others else "."
        return [
            Fact(
                point=point,
                text=text,
                link=f"https://github.com/{self.s.evidence_project}/settings/rules",
                detail={"source": source, "required_checks": checks, "rules": kinds},
            )
        ]

    def _deploy_after_tests(
        self, point: PointId, deploy: str, tests: str
    ) -> list[Fact]:
        found = []
        if self.runs:
            last = self.runs[0]
            found.append(self._run_fact(point, "The last run", last))
            on_default = next(
                (x for x in self.runs if x["head_branch"] == self.default), None
            )
            if on_default and on_default is not last:
                found.append(
                    self._run_fact(
                        point,
                        f"The last run on `{self.default}`",
                        on_default,
                        branch=False,
                    )
                )
        seen = set()
        for a in self.analyses.values():
            own = a.changed_paths
            for path, w in a.workflows.items():
                for job, j in w.jobs.items():
                    if deploy.lower() not in job.lower():
                        continue
                    key = (path, job, j.needs, path in own)
                    if key in seen:
                        continue
                    seen.add(key)
                    waits = ", ".join(f"`{n}`" for n in j.needs) or "nothing"
                    found.append(
                        Fact(
                            point=point,
                            text=f"In `{path}`, the job `{job}` waits for {waits}.",
                            credited_to=a.credit_for(path),
                            detail={
                                "workflow": path,
                                "job": job,
                                "needs": list(j.needs),
                                "waits_for_test": any(
                                    tests.lower() in n.lower() for n in j.needs
                                ),
                            },
                        )
                    )
        return found

    def _run_fact(
        self, point: PointId, label: str, run: dict[str, Any], branch: bool = True
    ) -> Fact:
        conclusion = run.get("conclusion") or run.get("status")
        where = f" on `{run['head_branch']}`" if branch else ""
        return Fact(
            point=point,
            text=f"{label}, “{run['name']}”{where}, "
            f"ended {conclusion} on {_date(run['created_at'])}.",
            link=run.get("html_url"),
            detail={
                "run": run["id"],
                "branch": run["head_branch"],
                "conclusion": conclusion,
                "date": _date(run["created_at"]),
            },
        )

    def _environments(self, point: PointId, environments: list[str]) -> list[Fact]:
        found = []
        for environment in environments:
            d = self.last_deployment_to(environment)
            if not d:
                continue
            r = self.github.get(
                f"repos/{self.s.evidence_project}/deployments/{d['id']}/statuses?per_page=1"
            )
            status = r.body[0] if r.status == 200 and r.body else {}
            state = status.get("state", "unknown")
            found.append(
                Fact(
                    point=point,
                    text=f"The last deployment to {environment}, "
                    f"on {_date(d['created_at'])}, "
                    f"runs commit `{d['sha'][:7]}` ({state}).",
                    link=f"https://github.com/{self.s.evidence_project}/commit/{d['sha']}",
                    detail={
                        "environment": d["environment"],
                        "sha": d["sha"],
                        "date": _date(d["created_at"]),
                        "state": state,
                        "url": status.get("environment_url"),
                    },
                )
            )
        return found
