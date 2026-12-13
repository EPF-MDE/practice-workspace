from __future__ import annotations

from dataclasses import dataclass

from app.store import (
    EvalAnswerPayload,
    EvalQuestionPayload,
    QuestionType,
    Record,
    SelfAssessmentPayload,
)

__all__ = ["FollowUp", "follow_up"]


@dataclass(frozen=True)
class FollowUp:
    wording: str
    link: str


def follow_up(
    question: EvalQuestionPayload, sent: EvalAnswerPayload, record: Record
) -> FollowUp | None:
    if question.type != QuestionType.SHOW or sent.dont_know:
        return None
    link = sent.link or _self_assessment_link(record, question)
    if link is None:
        return None
    written = question.follow_up if link == question.follow_up_link else None
    wording = written or question.follow_up_fallback
    return None if wording is None else FollowUp(wording, link)


def _self_assessment_link(record: Record, question: EvalQuestionPayload) -> str | None:
    assessment = record.latest(SelfAssessmentPayload, question.competency)
    if assessment is None or question.point is None:
        return None
    rated = assessment.payload.levels.get(question.point)
    return None if rated is None else rated.link
