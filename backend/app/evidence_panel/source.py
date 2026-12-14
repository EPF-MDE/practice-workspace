from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from enum import Enum
from typing import Protocol

from app.content import NamedReading, ReadingName
from app.course import COMPETENCIES, Group
from app.repository_reading import (
    CompetencyReading,
    LinkCheck,
    PointId,
    ReadingStore,
    RepositoryReading,
    StudentToRead,
)
from app.repository_reading.github import GitHubError
from app.roster import Student

from .panel import (
    NOT_READ_YET,
    READABLE_ACCESS,
    CoursePoints,
    Declaration,
    EvidencePanel,
    another_link_panel,
    build_panel,
    not_read_text,
    unavailable_panel,
    undeclared_panel,
)

logger = logging.getLogger("app.evidence_panel")


class RepositoryReadingSource(Protocol):
    def read(self, student: StudentToRead) -> RepositoryReading: ...

    def refresh(self, student: StudentToRead) -> RepositoryReading: ...

    def stored(self, student: StudentToRead) -> RepositoryReading | None: ...

    def check_links(
        self, student: StudentToRead, links: Mapping[str, str], reading_day: datetime
    ) -> list[LinkCheck]: ...


class PanelReading(Enum):
    STORED = "stored"
    STORED_OR_LIVE = "stored or live"
    REFRESH = "refresh"


def read_panel(
    competency: str,
    points: CoursePoints,
    source: RepositoryReadingSource,
    on_the_roster: Student,
    group: Group,
    declaration: Declaration | None,
    reading: PanelReading = PanelReading.STORED_OR_LIVE,
    links_checked_against: datetime | None = None,
) -> EvidencePanel:
    panel, student = _panel_and_student_read(
        competency, points, source, on_the_roster, group, declaration, reading
    )
    if links_checked_against is not None:
        panel.link_checks = _link_checks(
            source, student, points.top_level_links(), links_checked_against
        )
    return panel


def _link_checks(
    source: RepositoryReadingSource,
    student: StudentToRead | None,
    links: Mapping[str, str],
    reading_day: datetime,
) -> list[LinkCheck]:
    if student is not None and links:
        try:
            return source.check_links(student, links, reading_day)
        except Exception as error:
            logger.warning(
                "The links of %s could not be checked",
                student.login,
                extra={
                    "event": "link_check_failed",
                    "login": student.login,
                    "error": type(error).__name__,
                },
            )
    return [LinkCheck.not_verified(point, link) for point, link in links.items()]


def _panel_and_student_read(
    competency: str,
    points: CoursePoints,
    source: RepositoryReadingSource,
    on_the_roster: Student,
    group: Group,
    declaration: Declaration | None,
    reading: PanelReading,
) -> tuple[EvidencePanel, StudentToRead | None]:
    evidence_project = on_the_roster.evidence_project
    if declaration is not None:
        declared = declaration.repository
        if declared is None:
            return another_link_panel(competency, points, declaration), None
        if not declaration.declares_roster_evidence_project:
            if declaration.access.status != READABLE_ACCESS:
                return unavailable_panel(
                    competency,
                    declared,
                    declaration,
                    not_read_text(declaration.host, declared),
                ), None
            evidence_project = declared
    if evidence_project is None:
        return undeclared_panel(competency), None
    student = StudentToRead.for_student(on_the_roster, evidence_project, group)
    try:
        found = _repository_reading(source, student, reading)
    except Exception as error:
        logger.exception(
            "The Evidence Project of %s could not be read",
            student.login,
            extra={
                "event": "repository_reading_failed",
                "competency": competency,
                "login": student.login,
                "error": type(error).__name__,
                "github_status": (
                    error.status if isinstance(error, GitHubError) else None
                ),
            },
        )
        return unavailable_panel(
            competency, student.evidence_project, declaration
        ), student
    if found is None:
        return unavailable_panel(
            competency, student.evidence_project, declaration, NOT_READ_YET
        ), student
    return build_panel(competency, points, found, declaration), student


def _repository_reading(
    source: RepositoryReadingSource,
    student: StudentToRead,
    reading: PanelReading,
) -> RepositoryReading | None:
    match reading:
        case PanelReading.STORED:
            return source.stored(student)
        case PanelReading.STORED_OR_LIVE:
            return source.read(student)
        case PanelReading.REFRESH:
            return source.refresh(student)


class OfflineRepositoryReading:
    def __init__(
        self,
        seed: ReadingStore | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self._seed = seed
        self._now = now
        self._readings: dict[tuple[str, str], RepositoryReading] = {}
        self.refreshes = 0

    def put(self, reading: RepositoryReading) -> None:
        self._readings[reading.student.key] = reading

    def read(self, student: StudentToRead) -> RepositoryReading:
        seeded = self._seed.load(student) if self._seed else None
        found = self._readings.get(student.key) or seeded or self._empty(student)
        self._readings[student.key] = found
        return found

    def stored(self, student: StudentToRead) -> RepositoryReading | None:
        return self.read(student)

    def refresh(self, student: StudentToRead) -> RepositoryReading:
        self.refreshes += 1
        fresh = replace(self.read(student), last_checked_at=self._now())
        self._readings[student.key] = fresh
        return fresh

    def check_links(
        self, student: StudentToRead, links: Mapping[str, str], reading_day: datetime
    ) -> list[LinkCheck]:
        return [LinkCheck.not_verified(point, link) for point, link in links.items()]

    def _empty(self, student: StudentToRead) -> RepositoryReading:
        now = self._now()
        return RepositoryReading(
            student=student,
            default_branch="main",
            facts_computed_at=now,
            last_checked_at=now,
            branches_read=1,
            pull_requests_read=0,
            empty=True,
            competencies={
                c: _nothing_found(c, student.points.get(c, {})) for c in COMPETENCIES
            },
            made_for=student.points,
        )


def _nothing_found(
    competency: str, points: Mapping[str, NamedReading]
) -> CompetencyReading:
    declared = {
        PointId(p) for p, r in points.items() if r.name is ReadingName.DECLARED_LINK
    }
    return CompetencyReading(
        competency,
        [],
        [PointId(p) for p in points if p not in declared],
        [PointId(p) for p in points if p in declared],
    )


class LazyRepositoryReadingSource:
    def __init__(self, build: Callable[[], RepositoryReadingSource]):
        self._build = build
        self._source: RepositoryReadingSource | None = None
        self._lock = threading.Lock()

    def _get(self) -> RepositoryReadingSource:
        with self._lock:
            if self._source is None:
                self._source = self._build()
            return self._source

    def read(self, student: StudentToRead) -> RepositoryReading:
        return self._get().read(student)

    def refresh(self, student: StudentToRead) -> RepositoryReading:
        return self._get().refresh(student)

    def stored(self, student: StudentToRead) -> RepositoryReading | None:
        return self._get().stored(student)

    def check_links(
        self, student: StudentToRead, links: Mapping[str, str], reading_day: datetime
    ) -> list[LinkCheck]:
        return self._get().check_links(student, links, reading_day)
