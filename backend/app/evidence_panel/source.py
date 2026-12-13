from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from enum import Enum
from typing import Protocol

from app.repository_reading import (
    CompetencyReading,
    ReadingStore,
    RepositoryReading,
    StudentToRead,
)
from app.repository_reading.github import GitHubError
from app.repository_reading.reading import LOOKED_FOR, NOT_VISIBLE
from app.roster import Repository, Student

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


class PanelReading(Enum):
    STORED = "stored"
    STORED_OR_LIVE = "stored or live"
    REFRESH = "refresh"


def read_panel(
    competency: str,
    points: CoursePoints,
    source: RepositoryReadingSource,
    on_the_roster: Student,
    upstream: Repository | None,
    declaration: Declaration | None,
    reading: PanelReading = PanelReading.STORED_OR_LIVE,
) -> EvidencePanel:
    evidence_project = on_the_roster.evidence_project
    if declaration is not None:
        declared = declaration.repository
        if declared is None:
            return another_link_panel(competency, points, declaration)
        if not declaration.declares_roster_evidence_project:
            if declaration.access.status != READABLE_ACCESS:
                return unavailable_panel(
                    competency,
                    declared,
                    declaration,
                    not_read_text(declaration.host, declared),
                )
            evidence_project = declared
    if evidence_project is None:
        return undeclared_panel(competency)
    student = StudentToRead.for_student(on_the_roster, evidence_project, upstream)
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
        return unavailable_panel(competency, student.evidence_project, declaration)
    if found is None:
        return unavailable_panel(
            competency, student.evidence_project, declaration, NOT_READ_YET
        )
    return build_panel(competency, points, found, declaration)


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
                c: CompetencyReading(c, [], list(LOOKED_FOR[c]), list(NOT_VISIBLE[c]))
                for c in LOOKED_FOR
            },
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
