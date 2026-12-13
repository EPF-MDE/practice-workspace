from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from pydantic import ValidationError

from app.course import COMPETENCIES, Course
from app.roster import Repository, Student
from app.store import (
    CopiedReadingPayload,
    EvidenceRecordPayload,
    NoReadingToFreeze,
    ReadingToFreeze,
    Store,
    ValidatedRecordStands,
)

from .kinds import WRITES_PER_ENTRY, Refused

AT_MOST_ONE_FROZEN_READING_PER_COMPETENCY = len(COMPETENCIES)


@dataclass(frozen=True)
class StoredReading:
    repository: Repository
    last_checked_at: datetime
    data: bytes


class StoredReadings(Protocol):
    def of(self, student: Student) -> dict[Repository, StoredReading | None]: ...


def _once(items: Iterable[str]) -> tuple[set[str], set[str]]:
    seen: set[str] = set()
    twice: set[str] = set()
    for item in items:
        (twice if item in seen else seen).add(item)
    return seen, twice


def _differs(what: str, given: Iterable[str], expected: Iterable[str]) -> None:
    seen, twice = _once(given)
    expected = set(expected)
    problems = [
        f"{what} {', '.join(sorted(found))} {problem}"
        for problem, found in (
            ("missing", expected - seen),
            ("unknown", seen - expected),
            ("given twice", twice),
        )
        if found
    ]
    if problems:
        raise Refused(f"not a record: {'; '.join(problems)}")


def _is_in(repository: Repository, link: str) -> bool:
    at = rf"https://(www\.)?github\.com/{re.escape(repository)}(\.git)?([/?#]|$)"
    return re.match(at, link, re.IGNORECASE) is not None


@dataclass(frozen=True)
class EvidenceRecords:
    course: Course
    readings: StoredReadings

    def writes(self, entry: EvidenceRecordPayload) -> int:
        return WRITES_PER_ENTRY + AT_MOST_ONE_FROZEN_READING_PER_COMPETENCY

    @property
    def _scale(self) -> tuple[str, ...]:
        return tuple(level.id for level in self.course.scale.levels)

    def parse(self, text: str, student: Student) -> EvidenceRecordPayload:
        try:
            record = EvidenceRecordPayload.model_validate(json.loads(text))
        except (json.JSONDecodeError, ValidationError) as error:
            raise Refused(f"not a record: {error}") from error
        if record.nothing_to_read:
            return record
        _differs(
            "Competency", (c.competency for c in record.competencies), COMPETENCIES
        )
        for competency in record.competencies:
            points = self.course.competencies[competency.competency].content
            _differs(
                f"in {competency.competency}, point",
                (p.point for p in competency.points),
                (p.id for p in points.for_group(student.group).points),
            )
            for point in competency.points:
                if point.level not in self._scale:
                    raise Refused(
                        f"not a record: {point.point}'s level {point.level} is not "
                        f"on the Scale, {', '.join(self._scale)}"
                    )
        return record

    def send(self, store: Store, student: Student, entry: EvidenceRecordPayload) -> str:
        copied = [
            self._copied_reading(store, student, path) for path in entry.copied_readings
        ]
        if entry.nothing_to_read:
            self._refuse_if_something_to_read(store, student)
        to_freeze = (
            []
            if entry.nothing_to_read or store.record(student).evidence_is_frozen
            else self._to_freeze(student, copied)
        )
        try:
            written = store.send_evidence_record(student, entry, to_freeze)
        except (ValidatedRecordStands, NoReadingToFreeze) as refused:
            raise Refused(str(refused)) from refused
        return f"record version {written.version}"

    def would_write(self, entry: EvidenceRecordPayload) -> str:
        return "a record"

    def _refuse_if_something_to_read(self, store: Store, student: Student) -> None:
        found = [
            f"a stored reading of {repository}"
            for repository, reading in self.readings.of(student).items()
            if reading is not None
        ] + [stored.path for stored in store.copied_readings(student)]
        if store.record(student).evidence_is_frozen:
            found.append("what their record rests on")
        if found:
            raise Refused(
                f"{student.github_login} has something to read: {', '.join(found)}"
            )

    def _copied_reading(
        self, store: Store, student: Student, path: str
    ) -> CopiedReadingPayload:
        stored = store.copied_reading(path)
        if stored is None:
            raise Refused(f"{path}: no such copied reading")
        if stored.github_id != student.github_id:
            raise Refused(
                f"{path} is a copied reading of {stored.login}, "
                f"not of {student.github_login}"
            )
        if stored.reading.copied_at < self.course.calendar.reading_day_at:
            raise Refused(
                f"{path} was copied on {stored.reading.copied_at.isoformat()}, "
                "before the Reading Day"
            )
        return stored.reading

    def _to_freeze(
        self, student: Student, copied: list[CopiedReadingPayload]
    ) -> list[ReadingToFreeze]:
        stored = self.readings.of(student)
        if not stored and not copied:
            raise Refused(f"{student.github_login} has no stored reading to rest on")
        to_freeze = []
        for repository, reading in stored.items():
            problem = self._problem(student, repository, reading)
            if reading is not None and problem is None:
                to_freeze.append(ReadingToFreeze(repository, reading.data))
            elif problem and not any(_is_in(repository, c.link) for c in copied):
                raise Refused(problem)
        return to_freeze

    def _problem(
        self, student: Student, repository: Repository, reading: StoredReading | None
    ) -> str | None:
        if reading is None:
            return f"{student.github_login} has no stored reading of {repository}"
        if reading.last_checked_at < self.course.calendar.reading_day_at:
            return (
                f"{student.github_login}'s reading of {repository} was "
                f"last checked on {reading.last_checked_at.isoformat()}, before "
                "the Reading Day"
            )
        return None

    def describe(self, entry: EvidenceRecordPayload) -> str:
        if entry.nothing_to_read:
            return f"{entry.standing}, nothing to read"
        bands = ", ".join(
            f"{c.competency} {c.provisional_band}" for c in entry.competencies
        )
        return f"{entry.standing}, {bands}"
