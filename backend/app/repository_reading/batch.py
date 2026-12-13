from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

from app.course import COMPETENCIES
from app.roster import Repository, Student
from app.store import GITLAB, Store

from .reader import RepositoryReader
from .reading import RepositoryReading, StudentToRead, not_read_on_gitlab

Upstreams = Mapping[str, Repository | None]
ANOTHER_LINK = "not a repository: the Repository reading does not read this link"
SKIPPED = "skipped: already read since the Reading Day"
REFUSED = "refused: their Evidence reading's record exists in the Store"
NOT_ON_THE_ROSTER = "refused: not a login of the Roster"
NOT_DECLARED = "not declared: no Evidence Project to read"


@dataclass
class EvidenceProjects:
    to_read: list[StudentToRead] = field(default_factory=list)
    read_for: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    gitlab: dict[tuple[str, Repository], list[str]] = field(default_factory=dict)
    another_links: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    not_declared: dict[str, list[str]] = field(default_factory=dict)

    def add(
        self,
        student: Student,
        competency: str,
        evidence_project: Repository | None,
        upstream: Repository | None,
    ) -> None:
        if evidence_project is None:
            self.not_declared.setdefault(student.github_login, []).append(competency)
            return
        to_read = StudentToRead.for_student(student, evidence_project, upstream)
        if to_read.key not in self.read_for:
            self.to_read.append(to_read)
        self.read_for.setdefault(to_read.key, []).append(competency)

    def add_gitlab(
        self, student: Student, competency: str, project: Repository
    ) -> None:
        self.gitlab.setdefault((student.github_login, project), []).append(competency)

    def add_another_link(self, student: Student, competency: str, link: str) -> None:
        self.another_links.setdefault((student.github_login, link), []).append(
            competency
        )


def evidence_projects(
    students: list[Student], store: Store | None, upstreams: Upstreams
) -> EvidenceProjects:
    found = EvidenceProjects()
    records = [None] * len(students) if store is None else store.records(students)
    for student, record in zip(students, records, strict=True):
        upstream = upstreams[student.group]
        for competency in COMPETENCIES:
            declared = None if record is None else record.declaration(competency)
            if declared is None:
                found.add(student, competency, student.evidence_project, upstream)
            elif declared.repository_path is None:
                found.add_another_link(student, competency, declared.url)
            elif declared.host == GITLAB:
                found.add_gitlab(student, competency, declared.repository_path)
            else:
                found.add(student, competency, declared.repository_path, upstream)
    return found


def _label(student: StudentToRead) -> str:
    return f"{student.login}, {student.evidence_project}"


@dataclass
class BatchResult:
    readings: dict[str, RepositoryReading] = field(default_factory=dict)
    skipped: list[str] = field(default_factory=list)
    failures: dict[str, str] = field(default_factory=dict)


def _silent(line: str) -> None:
    pass


def read_all(
    students: list[StudentToRead],
    reader: RepositoryReader,
    log: Callable[[str], None] = _silent,
    skip_if_read_since: datetime | None = None,
) -> BatchResult:
    result = BatchResult()
    for s in students:
        try:
            if skip_if_read_since is not None:
                stored = reader.stored(s)
                if stored is not None and stored.last_checked_at >= skip_if_read_since:
                    result.skipped.append(_label(s))
                    log(f"{_label(s)}: {SKIPPED}")
                    continue
            reading = reader.read_now(s)
        except Exception as e:
            result.failures[_label(s)] = f"{type(e).__name__}: {e}"
            log(f"{_label(s)}: FAILED {result.failures[_label(s)]}")
            continue
        result.readings[_label(s)] = reading
        log(
            f"{_label(s)}: {reading.branches_read} branches, "
            f"{reading.pull_requests_read} pull requests, "
            f"{sum(len(c.facts) for c in reading.competencies.values())} facts"
        )
    return result


def _for(competencies: list[str]) -> str:
    return f"for {', '.join(competencies)}"


def summary(
    result: BatchResult,
    found: EvidenceProjects,
    refused: Mapping[str, str] | None = None,
) -> str:
    refused = refused or {}
    return (
        f"{len(result.readings)} repositories read, {len(result.skipped)} skipped, "
        f"{len(result.failures)} failed, {len(refused)} refused"
        + "".join(
            f"\n  {_label(r.student)}: read {_for(found.read_for[r.student.key])}"
            for r in result.readings.values()
            if r.student.key in found.read_for
        )
        + "".join(f"\n  {label}: {SKIPPED}" for label in result.skipped)
        + "".join(f"\n  {k}: {v}" for k, v in result.failures.items())
        + "".join(f"\n  {login}: {why}" for login, why in refused.items())
        + "".join(
            f"\n  {login}, {project} {_for(cs)}: {not_read_on_gitlab(project)}"
            for (login, project), cs in found.gitlab.items()
        )
        + "".join(
            f"\n  {login}, {link} {_for(cs)}: {ANOTHER_LINK}"
            for (login, link), cs in found.another_links.items()
        )
        + "".join(
            f"\n  {login} {_for(cs)}: {NOT_DECLARED}"
            for login, cs in found.not_declared.items()
        )
    )
