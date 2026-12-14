from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.repository_reading import STUDENT, Credit
from app.roster import Repository, Student
from app.store import (
    EvidenceRecordPayload,
    FrozenReadingPayload,
    Record,
    Store,
    StoredCopiedReading,
)

from .record import (
    CompetencyRecord,
    EvidenceRecord,
    Fact,
    FactsMissing,
    NoRecord,
    NothingToRead,
    PointRecord,
    Reading,
)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class _FrozenFact(_Frozen):
    point: str
    text: str
    link: str | None = None
    credited_to: Credit = STUDENT


class _FrozenCompetency(_Frozen):
    facts: list[_FrozenFact]
    not_visible: list[str] = Field(default_factory=list)


class _FrozenReading(_Frozen):
    point_ids: Literal[2]
    competencies: dict[str, _FrozenCompetency]


def _not_seen_by(repository: Repository) -> str:
    return (
        f"The Repository reading of {repository} does not see this point: "
        "the Student shows it at the Eval."
    )


@dataclass
class _Facts:
    by_point: dict[str, list[Fact]] = field(default_factory=dict)
    not_seen: dict[str, list[str]] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)

    def add(self, point: str, fact: Fact) -> None:
        self.by_point.setdefault(point, []).append(fact)

    def of(self, point: str) -> list[Fact]:
        return self.by_point.get(point, [])

    def not_seen_of(self, point: str) -> str | None:
        return " ".join(self.not_seen[point]) if point in self.not_seen else None


class StoredRecords:
    def __init__(self, store: Store, roster: Callable[[], Iterable[Student]]) -> None:
        self._store = store
        self._roster = roster
        self._frozen: dict[tuple[str, str | None], _FrozenReading] = {}
        self._copied: dict[str, StoredCopiedReading] = {}
        self._read: dict[tuple[int, int], Reading] = {}

    def record(self, login: str) -> Reading:
        student = next((s for s in self._roster() if s.github_login == login), None)
        if student is None:
            return NoRecord(login=login)
        return self._reading(self._store.record(student))

    def records(self, students: list[Student]) -> list[Reading]:
        return [self._reading(record) for record in self._store.records(students)]

    def _reading(self, record: Record) -> Reading:
        login = record.student.github_login
        entry = record.evidence_record()
        if entry is None:
            return NoRecord(login=login)
        payload = entry.payload
        key = (record.student.github_id, entry.version)
        if key not in self._read:
            self._read[key] = self._of_entry(login, payload)
        return self._read[key]

    def _of_entry(self, login: str, payload: EvidenceRecordPayload) -> Reading:
        if payload.nothing_to_read:
            return NothingToRead(login=login, standing=payload.standing)
        facts = self._facts(payload)
        if facts.missing:
            return FactsMissing(
                login=login, standing=payload.standing, readings=facts.missing
            )
        return EvidenceRecord(
            login=login,
            standing=payload.standing,
            competencies=[
                CompetencyRecord(
                    competency=competency.competency,
                    provisional_band=competency.provisional_band,
                    points=[
                        PointRecord(
                            point=point.point,
                            facts=facts.of(point.point),
                            not_seen=facts.not_seen_of(point.point),
                            reading_day_level=point.level,
                            reason=point.reason,
                            verification=point.verification,
                        )
                        for point in competency.points
                    ],
                )
                for competency in payload.competencies
            ],
        )

    def _facts(self, payload: EvidenceRecordPayload) -> _Facts:
        facts = _Facts()
        for frozen in payload.readings:
            reading = self._frozen_reading(frozen)
            if reading is None:
                facts.missing.append(frozen.path)
                continue
            for competency in reading.competencies.values():
                for found in competency.facts:
                    facts.add(
                        found.point,
                        Fact(
                            text=found.text,
                            link=found.link,
                            credited_to=found.credited_to,
                        ),
                    )
                for point in competency.not_visible:
                    facts.not_seen.setdefault(point, []).append(
                        _not_seen_by(frozen.repository)
                    )
        for path in payload.copied_readings:
            copied = self._copied_reading(path)
            if copied is None:
                facts.missing.append(path)
                continue
            for seen in copied.reading.facts:
                facts.add(
                    seen.point,
                    Fact(
                        text=seen.seen,
                        link=copied.reading.link,
                        file=seen.file,
                        minute=seen.minute,
                        credited_to=Credit(seen.credited_to),
                    ),
                )
        return facts

    def _frozen_reading(self, frozen: FrozenReadingPayload) -> _FrozenReading | None:
        key = (frozen.path, frozen.commit)
        if key not in self._frozen:
            data = self._store.frozen_reading(frozen)
            if data is None:
                return None
            try:
                self._frozen[key] = _FrozenReading.model_validate_json(data)
            except ValidationError:
                return None
        return self._frozen[key]

    def _copied_reading(self, path: str) -> StoredCopiedReading | None:
        if path not in self._copied:
            found = self._store.copied_reading(path)
            if found is None:
                return None
            self._copied[path] = found
        return self._copied[path]
