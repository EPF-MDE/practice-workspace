from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.auth import current_instructor, current_student
from app.course import Course
from app.roster import RosterSource, Student
from app.store import Store

from .states import Change, ChangeRefused, GroupSessions, SessionState, changes_from

NO_EVAL = "This Course has no Eval."
NO_SUCH_GROUP = "This Course has no such Group."
PAUSED = "Your Group's session is paused: it resumes when the Instructor says so."
CLOSED = "Your Group's session is closed."


class GroupSessionOut(BaseModel):
    group: str
    state: SessionState
    opens_at: str
    changes: list[Change]


class GroupSessionsOut(BaseModel):
    groups: list[GroupSessionOut]


class EvalQuestionOut(BaseModel):
    question: str | None


def _sessions(request: Request) -> GroupSessions:
    sessions: GroupSessions = request.app.state.group_sessions
    return sessions


def _course_with_eval(request: Request) -> Course:
    course: Course = request.app.state.course
    if course.eval is None:
        raise HTTPException(404, NO_EVAL)
    return course


def _group_session(request: Request, group: str) -> GroupSessionOut:
    course = _course_with_eval(request)
    opens_at = course.eval_opens_at(group)
    if opens_at is None:
        raise HTTPException(404, NO_SUCH_GROUP)
    state = _sessions(request).state(group)
    return GroupSessionOut(
        group=group,
        state=state,
        opens_at=course.calendar.in_course_time(opens_at),
        changes=changes_from(state),
    )


def student_in_open_session(
    request: Request, student: Student = Depends(current_student)
) -> Student:
    group_session = _group_session(request, student.group)
    if group_session.state == SessionState.NOT_OPEN:
        raise HTTPException(
            409, f"Your Group's session opens on {group_session.opens_at}."
        )
    if group_session.state == SessionState.PAUSED:
        raise HTTPException(409, PAUSED)
    if group_session.state == SessionState.CLOSED:
        raise HTTPException(409, CLOSED)
    return student


router = APIRouter()


@router.get("/api/eval/session", tags=["eval"])
def student_session(
    request: Request, student: Student = Depends(current_student)
) -> GroupSessionOut:
    return _group_session(request, student.group)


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
    course = _course_with_eval(request)
    return GroupSessionsOut(
        groups=[_group_session(request, group) for group in course.groups]
    )


@router.post(
    "/api/instructor/groups/{group}/{change}",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def change_group_session(
    group: str, change: Change, request: Request
) -> GroupSessionOut:
    _group_session(request, group)
    if change == Change.OPEN and change in changes_from(
        _sessions(request).state(group)
    ):
        _read_the_group_again(request, group)
    try:
        _sessions(request).change(group, change)
    except ChangeRefused as refused:
        raise HTTPException(409, str(refused)) from refused
    return _group_session(request, group)


def _read_the_group_again(request: Request, group: str) -> None:
    roster: RosterSource = request.app.state.roster
    store: Store = request.app.state.store
    store.read_again([s for s in roster.current() if s.group == group])
