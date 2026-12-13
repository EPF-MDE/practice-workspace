from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.auth import current_instructor, current_student
from app.course import Course, Eval
from app.roster import Student

from .states import Change, ChangeRefused, GroupSessions, SessionState

NO_EVAL = "This Course has no Eval."
NO_SUCH_GROUP = "This Course has no such Group."
PAUSED = "Your Group's Eval session is paused: it resumes when the Instructor says so."
CLOSED = "Your Group's Eval session is closed."


class GroupSessionOut(BaseModel):
    group: str
    state: SessionState
    opens_at: str


class GroupSessionsOut(BaseModel):
    groups: list[GroupSessionOut]


class EvalQuestionOut(BaseModel):
    question: str | None


def _sessions(request: Request) -> GroupSessions:
    sessions: GroupSessions = request.app.state.group_sessions
    return sessions


def _course_with_eval(request: Request) -> tuple[Course, Eval]:
    course: Course = request.app.state.course
    if course.eval is None:
        raise HTTPException(404, NO_EVAL)
    return course, course.eval


def _session_of(request: Request, group: str) -> GroupSessionOut:
    course, described = _course_with_eval(request)
    held = next((g for g in described.groups if g.name == group), None)
    if held is None:
        raise HTTPException(404, NO_SUCH_GROUP)
    opens_at = datetime.combine(
        described.date, held.session, tzinfo=course.calendar.time_zone
    )
    return GroupSessionOut(
        group=group,
        state=_sessions(request).state(group),
        opens_at=course.calendar.in_course_time(opens_at),
    )


def student_in_open_session(
    request: Request, student: Student = Depends(current_student)
) -> Student:
    session = _session_of(request, student.group)
    if session.state == SessionState.NOT_OPEN:
        raise HTTPException(
            409, f"Your Group's Eval session opens on {session.opens_at}."
        )
    if session.state == SessionState.PAUSED:
        raise HTTPException(409, PAUSED)
    if session.state == SessionState.CLOSED:
        raise HTTPException(409, CLOSED)
    return student


router = APIRouter()


@router.get("/api/eval/session", tags=["eval"])
def student_session(
    request: Request, student: Student = Depends(current_student)
) -> GroupSessionOut:
    return _session_of(request, student.group)


@router.get("/api/eval/question", tags=["eval"])
def current_question(
    _: Student = Depends(student_in_open_session),
) -> EvalQuestionOut:
    return EvalQuestionOut(question=None)


@router.get(
    "/api/instructor/groups",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def group_sessions(request: Request) -> GroupSessionsOut:
    _, described = _course_with_eval(request)
    return GroupSessionsOut(
        groups=[_session_of(request, group.name) for group in described.groups]
    )


@router.post(
    "/api/instructor/groups/{group}/{change}",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def change_group_session(
    group: str, change: Change, request: Request
) -> GroupSessionOut:
    _session_of(request, group)
    try:
        _sessions(request).change(group, change)
    except ChangeRefused as refused:
        raise HTTPException(409, str(refused)) from refused
    return _session_of(request, group)
