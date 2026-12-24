from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel

from app.band import lowest_rank_for_its_band
from app.closing import Scale
from app.course import Course, Eval
from app.store import EvalQuestionPayload, ProposalPayload, QuestionType, Verdict


class AgainstCriterion(StrEnum):
    FALLS_SHORT = "falls-short"
    MEETS = "meets"
    GOES_BEYOND = "goes-beyond"


class CriterionOut(BaseModel):
    level: str | None = None
    verdict: Verdict | None = None
    expectation: str


@dataclass(frozen=True)
class Criterion:
    aims_at: str
    shown: CriterionOut
    scale: Scale

    def against(self, proposal: ProposalPayload) -> AgainstCriterion | None:
        if proposal.level is None:
            met = proposal.verdict == self.aims_at
            return AgainstCriterion.MEETS if met else AgainstCriterion.FALLS_SHORT
        difference = self.scale.compare(proposal.level, self.aims_at)
        if difference is None:
            return None
        if difference > 0:
            return AgainstCriterion.GOES_BEYOND
        if difference < 0:
            return AgainstCriterion.FALLS_SHORT
        return AgainstCriterion.MEETS


@dataclass(frozen=True)
class Criteria:
    course: Course
    described: Eval
    group: str

    def of(self, question: EvalQuestionPayload) -> Criterion | None:
        aims_at = self._aims_at(question)
        if aims_at is None or aims_at not in question.expectation:
            return None
        expectation = question.expectation[aims_at]
        scale = self.course.scale
        shown = (
            CriterionOut(verdict=Verdict.YES, expectation=expectation)
            if question.type.takes_a_verdict
            else CriterionOut(level=scale.label(aims_at), expectation=expectation)
        )
        return Criterion(aims_at, shown, scale)

    def _aims_at(self, question: EvalQuestionPayload) -> str | None:
        match question.type:
            case QuestionType.JUSTIFICATION:
                return Verdict.YES
            case QuestionType.COMMON:
                return self._required_by_its_band(question)
            case drawn:
                return next(
                    (
                        level.id
                        for level in reversed(self.course.scale.levels)
                        if self.described.asked_at(level.id) == drawn
                    ),
                    None,
                )

    def _required_by_its_band(self, question: EvalQuestionPayload) -> str | None:
        content = self.course.competencies[question.competency].content
        levels = self.course.scale.levels
        rank = lowest_rank_for_its_band(
            question.point,
            {point.id: point.band for point in content.for_group(self.group).points},
            len(levels) - 1,
        )
        return None if rank is None else levels[rank].id
