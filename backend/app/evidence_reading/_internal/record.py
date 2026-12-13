from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.repository_reading import STUDENT, Credit


class Verification(StrEnum):
    PROVEN = "proven"
    DECLARED_NOT_VERIFIED = "declared, not verified"


class Standing(StrEnum):
    PROPOSED = "proposed"
    VALIDATED = "validated"


class ProvisionalBand(StrEnum):
    RESIT_NOT_EVALUABLE = "Resit/Not Evaluable"
    NEEDS_WORK = "Needs Work"
    BASIC = "Basic"
    SOLID_TO_BE_JUSTIFIED = "Solid, to be justified"
    SOLID = "Solid"
    OUTSTANDING = "Outstanding"


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Fact(_Record):
    text: str
    link: str | None = None
    credited_to: Credit = STUDENT

    @property
    def students_own(self) -> bool:
        return self.credited_to == STUDENT


class PointRecord(_Record):
    point: str
    facts: list[Fact]
    not_seen: str | None = None
    reading_day_level: str
    reason: str
    verification: Verification


class CompetencyRecord(_Record):
    competency: str
    points: list[PointRecord]
    provisional_band: ProvisionalBand

    def point(self, point: str) -> PointRecord:
        found = next((p for p in self.points if p.point == point), None)
        if found is None:
            raise KeyError(f"{self.competency} has no point {point}")
        return found


class EvidenceRecord(_Record):
    login: str
    standing: Standing
    competencies: list[CompetencyRecord]

    def competency(self, competency: str) -> CompetencyRecord:
        found = next((c for c in self.competencies if c.competency == competency), None)
        if found is None:
            raise KeyError(f"{self.login}'s record has no Competency {competency}")
        return found


class NothingToRead(_Record):
    login: str
    standing: Standing
    nothing_to_read: Literal[True] = True


class NoRecord(_Record):
    login: str


Reading = EvidenceRecord | NothingToRead | NoRecord
