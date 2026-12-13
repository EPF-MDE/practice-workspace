from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.course import Course, Eval
from app.group_session import GroupSession, GroupSessions, student_in_open_session
from app.proposals import Proposals
from app.roster import Student
from app.store import EvalAnswerPayload, Store

from .memory import EvalPaths
from .path import Place, Screen, place, seconds_spent

NOT_THE_CURRENT_QUESTION = (
    "This question's answer is already sent: it cannot be reopened nor sent twice."
)
NO_ANSWER = 'Write your answer, or send "I don\'t know".'
DONT_KNOW_ALONE = '"I don\'t know" is sent with no text and no link.'
NOT_A_LINK = (
    "The link must be a whole https link, such as "
    "https://github.com/you/your-project/pull/1."
)


class QuestionOut(BaseModel):
    number: int
    total: int
    wording: str
    competency: str
    competency_title: str
    budget_minutes: int
    seconds_spent: int


class EvalScreenOut(BaseModel):
    screen: Screen
    question: QuestionOut | None = None


class EvalAnswerIn(BaseModel):
    number: int
    text: str = ""
    link: str | None = None
    dont_know: bool = False


router = APIRouter()


def _paths(request: Request) -> EvalPaths:
    paths: EvalPaths = request.app.state.eval_paths
    return paths


def _now(request: Request) -> datetime:
    clock: Callable[[], datetime] = request.app.state.clock
    return clock()


def _course(request: Request) -> Course:
    course: Course = request.app.state.course
    return course


def _eval(request: Request) -> Eval:
    described = _course(request).eval
    if described is None:
        raise HTTPException(404)
    return described


def _place(request: Request, student: Student) -> tuple[Place, GroupSession]:
    store: Store = request.app.state.store
    sessions: GroupSessions = request.app.state.group_sessions
    session = sessions.session(student.group)
    return place(store.record(student), session, _eval(request).break_after), session


def _screen(request: Request, student: Student) -> EvalScreenOut:
    found, session = _place(request, student)
    if found.screen != Screen.QUESTION or found.current is None:
        return EvalScreenOut(screen=found.screen)
    current, now = found.current, _now(request)
    shown_at = _paths(request).shown_at(student, current, now)
    competency = current.question.competency
    return EvalScreenOut(
        screen=Screen.QUESTION,
        question=QuestionOut(
            number=current.number,
            total=current.total,
            wording=current.question.wording,
            competency=competency,
            competency_title=_course(request).competencies[competency].title,
            budget_minutes=_eval(request).minutes[competency],
            seconds_spent=seconds_spent(
                competency, found.answers, shown_at, now, session.pauses
            ),
        ),
    )


@router.get("/api/eval/question", tags=["eval"])
def current_question(
    request: Request, student: Student = Depends(student_in_open_session)
) -> EvalScreenOut:
    return _screen(request, student)


@router.post("/api/eval/answer", tags=["eval"])
def send_eval_answer(
    answer: EvalAnswerIn,
    request: Request,
    student: Student = Depends(student_in_open_session),
) -> EvalScreenOut:
    link = _checked(answer)
    store: Store = request.app.state.store
    with _paths(request).sending(student):
        found, _ = _place(request, student)
        current = found.current
        if (
            found.screen != Screen.QUESTION
            or current is None
            or current.number != answer.number
        ):
            raise HTTPException(409, NOT_THE_CURRENT_QUESTION)
        now = _now(request)
        sent = store.send_eval_answer(
            student,
            current.question.competency,
            EvalAnswerPayload(
                question_set_version=current.version,
                question=current.question.number,
                text=answer.text,
                link=link,
                dont_know=answer.dont_know,
                shown_at=_paths(request).shown_at(student, current, now),
                sent_at=now,
            ),
        )
    proposals: Proposals = request.app.state.proposals
    proposals.queue(student, sent)
    return _screen(request, student)


def _checked(answer: EvalAnswerIn) -> str | None:
    link = answer.link if answer.link and answer.link.strip() else None
    if answer.dont_know:
        if answer.text.strip() or link is not None:
            raise HTTPException(422, DONT_KNOW_ALONE)
        return None
    if not answer.text.strip():
        raise HTTPException(422, NO_ANSWER)
    if link is not None and not _https_link(link):
        raise HTTPException(422, NOT_A_LINK)
    return link


def _https_link(link: str) -> bool:
    if any(c.isspace() for c in link):
        return False
    try:
        parts = urlsplit(link)
    except ValueError:
        return False
    return parts.scheme == "https" and bool(parts.hostname)
