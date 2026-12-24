from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.course import Course, Eval
from app.follow_up import follow_up
from app.store import (
    DefocusPayload,
    EvalAnswerPayload,
    EvalQuestionPayload,
    ProposalPayload,
    Record,
    Verdict,
)

from .criterion import AgainstCriterion, Criteria, CriterionOut
from .rows import OnTheSet, PointOut


class ExpectationOut(BaseModel):
    level: str
    expectation: str


class ProposalOut(BaseModel):
    level: str | None = None
    verdict: Verdict | None = None
    quote: str | None = None
    link_read: bool
    borderline: bool
    strong_after_defocus: bool
    summary: str


class DeskNoteOut(BaseModel):
    asked: str
    settled_by: str
    at: datetime


class AnswerOut(BaseModel):
    follow_up: bool
    text: str
    link: str | None = None
    dont_know: bool
    defocus: list[DefocusPayload]
    proposal: ProposalOut | None = None
    desk_notes: list[DeskNoteOut]


class FollowUpOut(BaseModel):
    wording: str
    link: str
    answer: AnswerOut | None = None


class AnsweredQuestionOut(BaseModel):
    point: PointOut
    criterion: CriterionOut | None = None
    proposal: ProposalOut | None = None
    against_criterion: AgainstCriterion | None = None
    wording: str
    expectation: list[ExpectationOut]
    answer: AnswerOut
    follow_up: FollowUpOut | None = None
    to_ask_at_the_desk: str | None = None


class StudentDetailOut(BaseModel):
    name: str
    github_id: int
    github_login: str
    at_the_desk: bool
    summary: str | None = None
    answers: list[AnsweredQuestionOut] = []


def detail(
    record: Record,
    version: int | None,
    course: Course,
    described: Eval,
    at_the_desk: bool,
) -> StudentDetailOut:
    student = record.student
    out = StudentDetailOut(
        name=student.name,
        github_id=student.github_id,
        github_login=student.github_login,
        at_the_desk=at_the_desk,
    )
    on_the_set = OnTheSet.of(record, version, course.scale)
    if on_the_set is None:
        return out
    proposals = on_the_set.proposals
    shown = _Shown(record, on_the_set, Criteria(course, described, student.group))
    return out.model_copy(
        update={
            "summary": proposals[-1].payload.summary if proposals else None,
            "answers": [
                shown.question(question, first)
                for question, first in on_the_set.answered
            ],
        }
    )


def to_ask_at_the_desk(
    question: EvalQuestionPayload, first: EvalAnswerPayload, record: Record
) -> str | None:
    if follow_up(question, first, record) is not None:
        return None
    return question.follow_up or question.follow_up_fallback


class _Shown:
    def __init__(
        self, record: Record, on_the_set: OnTheSet, criteria: Criteria
    ) -> None:
        self._record = record
        self._on_the_set = on_the_set
        self._criteria = criteria

    def question(
        self, question: EvalQuestionPayload, first: EvalAnswerPayload
    ) -> AnsweredQuestionOut:
        shown = follow_up(question, first, self._record)
        after = self._on_the_set.answer(question.number, follow_up=True)
        criterion = self._criteria.of(question)
        proposal = self._on_the_set.deciding(question.number).proposal
        return AnsweredQuestionOut(
            point=self._on_the_set.point_of(question),
            criterion=None if criterion is None else criterion.shown,
            proposal=None if proposal is None else self._proposal(proposal),
            against_criterion=None
            if criterion is None or proposal is None
            else criterion.against(proposal),
            wording=question.wording,
            expectation=[
                ExpectationOut(
                    level=self._on_the_set.reading.label(level), expectation=text
                )
                for level, text in question.expectation.items()
            ],
            answer=self._answer(first),
            follow_up=None
            if shown is None
            else FollowUpOut(
                wording=shown.wording,
                link=shown.link,
                answer=None if after is None else self._answer(after.payload),
            ),
            to_ask_at_the_desk=to_ask_at_the_desk(question, first, self._record),
        )

    def _answer(self, answer: EvalAnswerPayload) -> AnswerOut:
        proposal = self._on_the_set.proposal(answer.question, answer.follow_up)
        return AnswerOut(
            follow_up=answer.follow_up,
            text=answer.text,
            link=answer.link,
            dont_know=answer.dont_know,
            defocus=answer.defocus,
            proposal=None if proposal is None else self._proposal(proposal),
            desk_notes=[
                DeskNoteOut(
                    asked=n.payload.asked, settled_by=n.payload.settled_by, at=n.at
                )
                for n in self._on_the_set.notes_on(answer.question, answer.follow_up)
            ],
        )

    def _proposal(self, proposal: ProposalPayload) -> ProposalOut:
        level = proposal.level
        return ProposalOut(
            level=None if level is None else self._on_the_set.reading.label(level),
            verdict=proposal.verdict,
            quote=proposal.quote,
            link_read=proposal.link_read,
            borderline=proposal.borderline,
            strong_after_defocus=proposal.strong_after_defocus,
            summary=proposal.summary,
        )
