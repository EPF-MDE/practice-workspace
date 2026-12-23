from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from app.auth import current_instructor, current_student
from app.course import Course
from app.roster import RosterSource, Student
from app.store import Store

from .routes import (
    SOLO_CLOSED,
    GroupSessionOut,
    GroupStudentOut,
    group_student,
    student_session_of,
)
from .sessions import eval_day_of, eval_of, now_of, solo_sessions_of
from .solo import SoloRefused

NOT_ON_THE_ROSTER = "No Student on the Roster has this GitHub id."

router = APIRouter()


@router.post(
    "/api/instructor/students/{github_id}/solo-session",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def allow_solo_session(github_id: int, request: Request) -> GroupStudentOut:
    course: Course = request.app.state.course
    eval_of(course)
    roster: RosterSource = request.app.state.roster
    student = roster.current().find(github_id)
    if student is None:
        raise HTTPException(404, NOT_ON_THE_ROSTER)
    solo_sessions_of(request).allow(student, now_of(request))
    store: Store = request.app.state.store
    return group_student(store.record(student))


@router.post("/api/eval/solo-session", tags=["eval"])
def start_solo_session(
    request: Request, student: Student = Depends(current_student)
) -> GroupSessionOut:
    try:
        solo_sessions_of(request).start(student, eval_day_of(request), now_of(request))
    except SoloRefused as refused:
        raise HTTPException(refused.status, str(refused)) from refused
    return student_session_of(request, student)


@router.post("/api/eval/solo-session/back", tags=["eval"])
def end_solo_break(
    request: Request, student: Student = Depends(current_student)
) -> GroupSessionOut:
    now = now_of(request)
    if eval_day_of(request).is_over(now):
        raise HTTPException(409, SOLO_CLOSED)
    try:
        solo_sessions_of(request).end_break(student, now)
    except SoloRefused as refused:
        raise HTTPException(refused.status, str(refused)) from refused
    return student_session_of(request, student)
