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
from .path import (
    BEFORE_THE_FIRST_QUESTION,
    Asked,
    Choice,
    Current,
    Place,
    Screen,
    place,
    seconds_spent,
    waiting_for_reason,
)

NOT_THE_CURRENT_QUESTION = (
    "This question's answer is already sent: it cannot be reopened nor sent twice."
)
NOT_THIS_SCREEN = "This screen is not the one shown now: follow the page."
NOT_THE_CHOICE = "There is no choice to make now: answer the question shown."
SAY_WHY_FIRST = "Say why you left the Eval before you send this answer."
NO_ANSWER = 'Write your answer, or send "I don\'t know".'
DONT_KNOW_ALONE = '"I don\'t know" is sent with no text and no link.'
NOT_A_LINK = (
    "The link must be a whole https link, such as "
    "https://github.com/you/your-project/pull/1."
)


class DraftOut(BaseModel):
    text: str
    link: str


class QuestionOut(BaseModel):
    number: int
    total: int
    asked: Asked
    wording: str
    link: str | None = None
    competency: str
    competency_title: str
    budget_minutes: int
    seconds_spent: int
    question_set_version: int
    draft: DraftOut | None = None


class EvalScreenOut(BaseModel):
    screen: Screen
    question: QuestionOut | None = None
    rules: str | None = None


class PassedIn(BaseModel):
    screen: Screen


class EvalAnswerIn(BaseModel):
    number: int
    follow_up: bool = False
    text: str = ""
    link: str | None = None
    dont_know: bool = False


class EvalChoiceIn(BaseModel):
    choice: Choice


router = APIRouter()


def paths_of(request: Request) -> EvalPaths:
    paths: EvalPaths = request.app.state.eval_paths
    return paths


def now_of(request: Request) -> datetime:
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


def place_of(request: Request, student: Student) -> tuple[Place, GroupSession]:
    store: Store = request.app.state.store
    sessions: GroupSessions = request.app.state.group_sessions
    session = sessions.session(student.group)
    record = store.record(student)
    choice = paths_of(request).choice(
        student, session.question_set_version(student.github_id)
    )
    found = place(
        record,
        session,
        _eval(request).break_after,
        choice,
        paths_of(request).passed(student),
    )
    return found, session


def asked_now(
    request: Request, student: Student, number: int, follow_up: bool
) -> Current:
    found, _ = place_of(request, student)
    current = found.current
    if (
        found.screen != Screen.QUESTION
        or current is None
        or current.number != number
        or (current.asked == Asked.FOLLOW_UP) != follow_up
    ):
        raise HTTPException(409, NOT_THE_CURRENT_QUESTION)
    return current


def _screen(request: Request, student: Student) -> EvalScreenOut:
    found, session = place_of(request, student)
    if found.screen == Screen.RULES:
        return EvalScreenOut(screen=found.screen, rules=_eval(request).rules)
    if found.screen != Screen.QUESTION or found.current is None:
        return EvalScreenOut(screen=found.screen)
    current, now = found.current, now_of(request)
    shown_at = paths_of(request).shown_at(student, current, now)
    draft = paths_of(request).draft(student, current)
    competency = current.question.competency
    return EvalScreenOut(
        screen=Screen.QUESTION,
        question=QuestionOut(
            number=current.number,
            total=current.total,
            asked=current.asked,
            wording=current.wording,
            link=current.link,
            competency=competency,
            competency_title=_course(request).competencies[competency].title,
            budget_minutes=_eval(request).minutes[competency],
            seconds_spent=seconds_spent(
                competency, found.answers, shown_at, now, session.pauses
            ),
            question_set_version=current.version,
            draft=None if draft is None else DraftOut(text=draft.text, link=draft.link),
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
    with paths_of(request).sending(student):
        current = asked_now(request, student, answer.number, answer.follow_up)
        defocus = paths_of(request).defocus(student, current)
        if waiting_for_reason(defocus) is not None:
            raise HTTPException(409, SAY_WHY_FIRST)
        now = now_of(request)
        sent = store.send_eval_answer(
            student,
            current.question.competency,
            EvalAnswerPayload(
                question_set_version=current.version,
                question=current.question.number,
                follow_up=current.asked == Asked.FOLLOW_UP,
                text=answer.text,
                link=link,
                dont_know=answer.dont_know,
                defocus=list(defocus),
                shown_at=paths_of(request).shown_at(student, current, now),
                sent_at=now,
            ),
        )
        paths_of(request).drop_draft(student, current)
    proposals: Proposals = request.app.state.proposals
    proposals.queue(student, sent)
    return _screen(request, student)


@router.post("/api/eval/passed", tags=["eval"])
def pass_screen(
    passed: PassedIn,
    request: Request,
    student: Student = Depends(student_in_open_session),
) -> EvalScreenOut:
    with paths_of(request).sending(student):
        found, _ = place_of(request, student)
        if (
            passed.screen not in BEFORE_THE_FIRST_QUESTION
            or found.screen != passed.screen
        ):
            raise HTTPException(409, NOT_THIS_SCREEN)
        paths_of(request).pass_screen(student, passed.screen)
    return _screen(request, student)


@router.post("/api/eval/choice", tags=["eval"])
def choose_changed_constraint_or_finish(
    chosen: EvalChoiceIn,
    request: Request,
    student: Student = Depends(student_in_open_session),
) -> EvalScreenOut:
    with paths_of(request).sending(student):
        found, session = place_of(request, student)
        version = session.question_set_version(student.github_id)
        if found.screen != Screen.CHANGED_CONSTRAINT_OR_FINISH or version is None:
            raise HTTPException(409, NOT_THE_CHOICE)
        paths_of(request).choose(student, version, chosen.choice)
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
