from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from typing import Any, NewType

from pydantic import BaseModel

from app.content import NamedReading, ReadingName
from app.course import CourseBranches, Group, PointsToRead
from app.roster import Repository, Student

PointId = NewType("PointId", str)

NOT_SEEN: Mapping[ReadingName, str] = {
    ReadingName.JOB_PRESENT: (
        "It sees the job in a workflow on your default branch, not whether it runs "
        "nor what it checks."
    ),
    ReadingName.RED_THEN_GREEN: (
        "It sees a pull request's checks go red, then green, not what changed "
        "between the two."
    ),
    ReadingName.MERGE_RULE: (
        "It sees the rules on your default branch, not whether anyone went around them."
    ),
    ReadingName.DEPLOY_AFTER_TESTS: (
        "It sees the last runs and what the deploy job waits for, not what the "
        "tests check."
    ),
    ReadingName.ENVIRONMENTS: (
        "It sees the deployments GitHub records, not one made outside GitHub nor "
        "what runs there."
    ),
    ReadingName.ERROR_IDENTITY: (
        "It sees code that sends errors with an identity, yours or that of the "
        "course's branch you built on, not the errors the tool received."
    ),
    ReadingName.FIX_IN_PRODUCTION: (
        "It sees a merged fix in the last production deployment, not whether it "
        "fixed the error."
    ),
    ReadingName.DECLARED_LINK: (
        "Not visible from your Evidence Project: show it at the Eval."
    ),
}


def not_seen(reading: NamedReading) -> str:
    return NOT_SEEN[reading.name]


Credit = NewType("Credit", str)

STUDENT = Credit("student")


class ChangedFile(BaseModel):
    path: str
    additions: int | None = None
    changes: int | None = None


_STORED_GROUP = "project"
_VERSION_KEY = "point_ids"
_VERSION_WITH_THE_POINTS_OF_THE_COURSE_FOLDER = 3
_VERSION_AFTER_THE_C2_SWAP = 2
_IDS_BEFORE_C2_SWAP = {"C2.a": "C2.b", "C2.b": "C2.a"}
_CHANGED_FILES_BEFORE_THEY_LEFT_THE_POINTS = "C1"
_KEYS_BEFORE_RENAME = {"facts_computed_at": "read_at", "last_checked_at": "checked_at"}


@dataclass(frozen=True)
class StudentToRead:
    login: str
    group: str
    evidence_project: Repository
    upstream: Repository | None = field(default=None, compare=False)
    course_branches: CourseBranches = field(default=CourseBranches(), compare=False)
    points: PointsToRead = field(default_factory=dict, compare=False)

    @classmethod
    def for_student(
        cls, student: Student, evidence_project: Repository, group: Group
    ) -> StudentToRead:
        return cls(
            student.github_login,
            student.group,
            evidence_project,
            group.upstream,
            group.branches,
            group.readings,
        )

    @property
    def key(self) -> tuple[str, str]:
        return self.login, self.evidence_project.lower()


def not_read_on_gitlab(repository: Repository) -> str:
    return (
        f"The workspace cannot read a GitLab project: nothing of `{repository}` is "
        "read here, which says nothing about the work. Show the evidence at the Eval."
    )


@dataclass(frozen=True)
class Fact:
    point: PointId | None
    text: str
    credited_to: Credit = STUDENT
    link: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CompetencyReading:
    competency: str
    facts: list[Fact]
    nothing_found: list[PointId]
    not_visible: list[PointId]

    @classmethod
    def nothing_read_yet(
        cls, competency: str, points: Mapping[str, NamedReading]
    ) -> CompetencyReading:
        return cls(
            competency,
            [],
            [PointId(p) for p, r in points.items() if r.looks_in_repository],
            [PointId(p) for p, r in points.items() if not r.looks_in_repository],
        )

    def facts_for(self, point: PointId) -> list[Fact]:
        return [f for f in self.facts if f.point == point]

    def points_found(self) -> list[PointId]:
        return list(dict.fromkeys(f.point for f in self.facts if f.point is not None))

    def received(self) -> dict[PointId, list[Credit]]:
        credits: dict[PointId, list[Credit]] = {}
        for f in self.facts:
            if f.point is None:
                continue
            credits.setdefault(f.point, [])
            if f.credited_to not in credits[f.point]:
                credits[f.point].append(f.credited_to)
        return {p: c for p, c in credits.items() if STUDENT not in c}


@dataclass(frozen=True)
class RepositoryReading:
    student: StudentToRead
    default_branch: str
    facts_computed_at: datetime
    last_checked_at: datetime
    branches_read: int
    pull_requests_read: int
    empty: bool
    competencies: dict[str, CompetencyReading]
    refs: dict[str, dict[str, Any]] = field(default_factory=dict)
    upstream_shas: dict[str, str] = field(default_factory=dict)
    changed_files: list[Fact] = field(default_factory=list)
    made_for: PointsToRead | None = None

    def __getitem__(self, competency: str) -> CompetencyReading:
        return self.competencies[competency]

    def reads(self, student: StudentToRead) -> bool:
        return self.student.key == student.key

    def made_for_the_points_of(self, student: StudentToRead) -> bool:
        return self.made_for is not None and self.made_for == student.points

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["made_for"] = (
            None
            if self.made_for is None
            else {
                competency: {
                    point: {"reading": r.name, "parameters": dict(r.parameters)}
                    for point, r in points.items()
                }
                for competency, points in self.made_for.items()
            }
        )
        s = self.student
        d["student"] = {
            "login": s.login,
            _STORED_GROUP: s.group,
            "evidence_project": s.evidence_project,
        }
        d["facts_computed_at"] = self.facts_computed_at.isoformat()
        d["last_checked_at"] = self.last_checked_at.isoformat()
        d[_VERSION_KEY] = _VERSION_WITH_THE_POINTS_OF_THE_COURSE_FOLDER
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> RepositoryReading:
        version = d.get(_VERSION_KEY, 1)
        if version < _VERSION_WITH_THE_POINTS_OF_THE_COURSE_FOLDER:
            competencies, changed_files = _closed_list_of_points(d, version)
            made_for: PointsToRead | None = None
        else:
            competencies = {
                k: CompetencyReading(
                    competency=c["competency"],
                    facts=[Fact(**f) for f in c["facts"]],
                    nothing_found=c["nothing_found"],
                    not_visible=c["not_visible"],
                )
                for k, c in d["competencies"].items()
            }
            changed_files = [Fact(**f) for f in d["changed_files"]]
            made_for = _stored_made_for(d["made_for"])
        return cls(
            student=_stored_student(d["student"]),
            default_branch=d["default_branch"],
            facts_computed_at=_stored_instant(d, "facts_computed_at"),
            last_checked_at=_stored_instant(d, "last_checked_at"),
            branches_read=d["branches_read"],
            pull_requests_read=d["pull_requests_read"],
            empty=d["empty"],
            competencies=competencies,
            refs=d.get("refs", {}),
            upstream_shas=d.get("upstream_shas", {}),
            changed_files=changed_files,
            made_for=made_for,
        )


def _stored_made_for(
    d: dict[str, dict[str, dict[str, Any]]] | None,
) -> PointsToRead | None:
    if d is None:
        return None
    return {
        competency: {
            point: NamedReading(ReadingName(r["reading"]), r["parameters"])
            for point, r in points.items()
        }
        for competency, points in d.items()
    }


def _closed_list_of_points(
    d: dict[str, Any], version: int
) -> tuple[dict[str, CompetencyReading], list[Fact]]:
    point = _stored_point(version)
    changed_files: list[Fact] = []
    competencies = {}
    for k, c in d["competencies"].items():
        facts = [Fact(**{**f, "point": point(f["point"])}) for f in c["facts"]]
        changed_files += [
            replace(f, point=None) for f in facts if _was_changed_files(f.point)
        ]
        competencies[k] = CompetencyReading(
            competency=c["competency"],
            facts=[f for f in facts if not _was_changed_files(f.point)],
            nothing_found=[
                point(p) for p in c["nothing_found"] if not _was_changed_files(p)
            ],
            not_visible=[point(p) for p in c["not_visible"]],
        )
    return competencies, changed_files


def _was_changed_files(point: str | None) -> bool:
    return point == _CHANGED_FILES_BEFORE_THEY_LEFT_THE_POINTS


def _stored_point(version: int) -> Callable[[str], PointId]:
    if version >= _VERSION_AFTER_THE_C2_SWAP:
        return PointId
    return lambda p: PointId(_IDS_BEFORE_C2_SWAP.get(p, p))


def _stored_student(d: dict[str, Any]) -> StudentToRead:
    return StudentToRead(
        d["login"], d[_STORED_GROUP], Repository(d["evidence_project"])
    )


def _stored_instant(d: dict[str, Any], key: str) -> datetime:
    stored = d[key] if key in d else d[_KEYS_BEFORE_RENAME[key]]
    return datetime.fromisoformat(stored)
