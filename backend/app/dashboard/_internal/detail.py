from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from pydantic import BaseModel

from app.closing import Scale
from app.follow_up import follow_up
from app.store import (
    DefocusPayload,
    DeskNotePayload,
    Entry,
    EvalAnswerPayload,
    EvalQuestionPayload,
    ProposalPayload,
    Record,
    Verdict,
)

from .rows import PointOut, Reading, on_the_set, point_of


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
    record: Record, version: int | None, scale: Scale, at_the_desk: bool
) -> StudentDetailOut:
    student = record.student
    out = StudentDetailOut(
        name=student.name,
        github_id=student.github_id,
        github_login=student.github_login,
        at_the_desk=at_the_desk,
    )
    question_set = None if version is None else record.question_set(version)
    if version is None or question_set is None:
        return out
    evidence = record.evidence_record()
    on_this_set = _OnTheSet(
        record,
        version,
        Reading(None if evidence is None else evidence.payload, scale),
    )
    proposals = on_this_set.proposals
    return out.model_copy(
        update={
            "summary": proposals[-1].payload.summary if proposals else None,
            "answers": [
                answered
                for question in question_set.payload.questions
                if (answered := on_this_set.answered(question)) is not None
            ],
        }
    )


class _OnTheSet:
    def __init__(self, record: Record, version: int, reading: Reading) -> None:
        self._record = record
        self._reading = reading
        self.answers = on_the_set(record, EvalAnswerPayload, version)
        self.proposals = on_the_set(record, ProposalPayload, version)
        self._notes = on_the_set(record, DeskNotePayload, version)

    def answered(self, question: EvalQuestionPayload) -> AnsweredQuestionOut | None:
        first = self._answer(question.number, follow_up=False)
        if first is None:
            return None
        shown = follow_up(question, first.payload, self._record)
        if shown is None:
            to_ask = question.follow_up or question.follow_up_fallback
        else:
            to_ask = None
        return AnsweredQuestionOut(
            point=point_of(question, self.answers, self.proposals, self._reading),
            wording=question.wording,
            expectation=[
                ExpectationOut(level=self._reading.label(level), expectation=text)
                for level, text in question.expectation.items()
            ],
            answer=self._answer_out(first.payload),
            follow_up=None
            if shown is None
            else FollowUpOut(
                wording=shown.wording,
                link=shown.link,
                answer=self._answer_out_for(question.number, follow_up=True),
            ),
            to_ask_at_the_desk=to_ask,
        )

    def _answer(
        self, question: int, follow_up: bool
    ) -> Entry[EvalAnswerPayload] | None:
        return answer_of(self.answers, question, follow_up)

    def _answer_out_for(self, question: int, follow_up: bool) -> AnswerOut | None:
        found = self._answer(question, follow_up)
        return None if found is None else self._answer_out(found.payload)

    def _answer_out(self, answer: EvalAnswerPayload) -> AnswerOut:
        return AnswerOut(
            follow_up=answer.follow_up,
            text=answer.text,
            link=answer.link,
            dont_know=answer.dont_know,
            defocus=answer.defocus,
            proposal=self._proposal(answer),
            desk_notes=[
                DeskNoteOut(
                    asked=n.payload.asked, settled_by=n.payload.settled_by, at=n.at
                )
                for n in _on_the_answer(self._notes, answer)
            ],
        )

    def _proposal(self, answer: EvalAnswerPayload) -> ProposalOut | None:
        found = _on_the_answer(self.proposals, answer)
        if not found:
            return None
        proposal = found[-1].payload
        return ProposalOut(
            level=None
            if proposal.level is None
            else self._reading.label(proposal.level),
            verdict=proposal.verdict,
            quote=proposal.quote,
            link_read=proposal.link_read,
            borderline=proposal.borderline,
            strong_after_defocus=proposal.strong_after_defocus,
            summary=proposal.summary,
        )


def answer_of(
    answers: Sequence[Entry[EvalAnswerPayload]], question: int, follow_up: bool
) -> Entry[EvalAnswerPayload] | None:
    found = _on(answers, question, follow_up)
    return found[0] if found else None


def _on_the_answer[P: (ProposalPayload, DeskNotePayload)](
    entries: Sequence[Entry[P]], answer: EvalAnswerPayload
) -> list[Entry[P]]:
    return _on(entries, answer.question, answer.follow_up)


def _on[P: (EvalAnswerPayload, ProposalPayload, DeskNotePayload)](
    entries: Sequence[Entry[P]], question: int, follow_up: bool
) -> list[Entry[P]]:
    return [
        e
        for e in entries
        if e.payload.question == question and e.payload.follow_up == follow_up
    ]
