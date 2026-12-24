from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.auth import current_student
from app.course import Course
from app.group_session import SessionState, may_start_alone
from app.roster import Student
from app.store import (
    CanDoPayload,
    Entry,
    EvalAnswerPayload,
    EvalQuestionPayload,
    Record,
    Store,
)

from .path import Screen
from .routes import course_of, paths_of, place_in

LONGEST_SENTENCE = 300
_I_CAN_TYPED_AGAIN = re.compile(r"^i can( |$)", re.IGNORECASE)

NOT_OVER = "Your Eval is not over: follow the page."
ALREADY_SENT = "Your sentence is already sent: it is sent once."
NOT_ANSWERED = "Choose one of the questions you answered."
NO_SENTENCE = 'Finish the sentence: "I can ...".'
TOO_LONG = f"Keep your sentence under {LONGEST_SENTENCE} characters."


class EndingScreen(StrEnum):
    CHOICE = "choice"
    CAN_DO = "can-do"
    ONLY_DONT_KNOW = "only-dont-know"
    NO_ANSWER = "no-answer"


class SentOut(BaseModel):
    follow_up: bool
    text: str
    link: str | None = None


class AnsweredOut(BaseModel):
    number: int
    statement_html: str | None = None
    sent: list[SentOut]


class CompetencyAnsweredOut(BaseModel):
    competency: str
    title: str
    answered: list[AnsweredOut]


class CanDoOut(BaseModel):
    i_can: str
    sent: list[SentOut]


class EndingOut(BaseModel):
    screen: EndingScreen
    competencies: list[CompetencyAnsweredOut] = []
    can_do: CanDoOut | None = None


class CanDoIn(BaseModel):
    number: int
    i_can: str


@dataclass(frozen=True)
class Answered:
    question: EvalQuestionPayload
    sent: tuple[EvalAnswerPayload, ...]


@dataclass(frozen=True)
class Ended:
    any_answer: bool
    answered: tuple[Answered, ...]
    can_do: CanDoPayload | None


def ended(
    record: Record,
    version: int | None,
    answers: Sequence[Entry[EvalAnswerPayload]],
) -> Ended:
    question_set = None if version is None else record.question_set(version)
    questions = [] if question_set is None else question_set.payload.questions
    known = [a.payload for a in answers if not a.payload.dont_know]
    return Ended(
        any_answer=bool(answers),
        answered=tuple(
            Answered(question, sent)
            for question in questions
            if (sent := tuple(a for a in known if a.question == question.number))
        ),
        can_do=next(
            (
                e.payload
                for e in record.all(CanDoPayload)
                if e.payload.question_set_version == version
            ),
            None,
        ),
    )


router = APIRouter()


def _ended(request: Request, student: Student) -> Ended:
    store: Store = request.app.state.store
    record = store.record(student)
    found, session = place_in(request, record)
    closed = session.state == SessionState.CLOSED
    if found.screen != Screen.END and (not closed or may_start_alone(request, record)):
        raise HTTPException(409, NOT_OVER)
    return ended(record, session.question_set_version(student.github_id), found.answers)


def _sent(answered: Answered) -> list[SentOut]:
    return [
        SentOut(follow_up=a.follow_up, text=a.text, link=a.link) for a in answered.sent
    ]


def _out(course: Course, group: str, over: Ended) -> EndingOut:
    if over.can_do is not None:
        proof = next(
            a for a in over.answered if a.question.number == over.can_do.question
        )
        return EndingOut(
            screen=EndingScreen.CAN_DO,
            can_do=CanDoOut(i_can=over.can_do.i_can, sent=_sent(proof)),
        )
    if not over.answered:
        return EndingOut(
            screen=EndingScreen.ONLY_DONT_KNOW
            if over.any_answer
            else EndingScreen.NO_ANSWER
        )
    return EndingOut(
        screen=EndingScreen.CHOICE,
        competencies=[
            _competency(course, group, id, over.answered)
            for id in dict.fromkeys(a.question.competency for a in over.answered)
        ],
    )


def _competency(
    course: Course, group: str, id: str, answered: Sequence[Answered]
) -> CompetencyAnsweredOut:
    competency = course.competencies[id]
    statements = {
        point.id: point.statement_html
        for point in competency.content.for_group(group).points
    }
    return CompetencyAnsweredOut(
        competency=id,
        title=competency.title,
        answered=[
            AnsweredOut(
                number=a.question.number,
                statement_html=statements.get(a.question.point),
                sent=_sent(a),
            )
            for a in answered
            if a.question.competency == id
        ],
    )


def _sentence(said: str) -> str:
    sentence = _I_CAN_TYPED_AGAIN.sub("", " ".join(said.split()))
    if not sentence:
        raise HTTPException(422, NO_SENTENCE)
    if len(sentence) > LONGEST_SENTENCE:
        raise HTTPException(422, TOO_LONG)
    return sentence


@router.get("/api/eval/ending", tags=["eval"])
def ending(request: Request, student: Student = Depends(current_student)) -> EndingOut:
    return _out(course_of(request), student.group, _ended(request, student))


@router.post("/api/eval/can-do", tags=["eval"])
def send_can_do(
    said: CanDoIn, request: Request, student: Student = Depends(current_student)
) -> EndingOut:
    sentence = _sentence(said.i_can)
    store: Store = request.app.state.store
    with paths_of(request).sending(student):
        over = _ended(request, student)
        if over.can_do is not None:
            raise HTTPException(409, ALREADY_SENT)
        chosen = next(
            (a for a in over.answered if a.question.number == said.number), None
        )
        if chosen is None:
            raise HTTPException(422, NOT_ANSWERED)
        store.send_can_do(
            student,
            chosen.question.competency,
            CanDoPayload(
                question_set_version=chosen.sent[0].question_set_version,
                question=chosen.question.number,
                i_can=sentence,
            ),
        )
        return _out(course_of(request), student.group, _ended(request, student))
