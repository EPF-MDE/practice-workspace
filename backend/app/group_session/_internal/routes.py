from __future__ import annotations

from datetime import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.auth import current_instructor, current_student
from app.course import Course
from app.evidence_reading import EvidenceReading, without_its_facts
from app.proposals import Proposals
from app.roster import RosterSource, Student
from app.store import Record, Store

from .sessions import (
    eval_day_of,
    eval_of,
    eval_with_group,
    group_sessions_of,
    now_of,
    session_of,
)
from .solo import SoloStanding, question_set_held_to, solo_of, standing
from .states import Change, ChangeRefused, SessionState, changes_from

NOT_OPEN = "Your Group's session is not open: the Instructor opens it."
PAUSED = "Your Group's session is paused: it resumes when the Instructor says so."
CLOSED = "Your Group's session is closed."
SOLO_PAUSED = "You are on your break: say when you are back."
SOLO_CLOSED = "Your Eval is closed: the Eval's date is over."
NO_BACK_AT = "Say when the Group is back from the break, as HH:MM."


class SoloSessionOut(BaseModel):
    started: bool
    can_start: bool
    day_over: bool


class GroupSessionOut(BaseModel):
    group: str
    state: SessionState
    eval_day: str
    changes: list[Change]
    back_at: str | None
    solo_session: SoloSessionOut | None = None


class GroupStudentOut(BaseModel):
    github_id: int
    name: str
    solo_session: SoloStanding


class InstructorGroupSessionOut(GroupSessionOut):
    without_question_set: list[str]
    without_evidence_record: list[str]
    students: list[GroupStudentOut]


class GroupSessionsOut(BaseModel):
    break_after: str
    groups: list[InstructorGroupSessionOut]


class ChangeIn(BaseModel):
    back_at: time | None = None


def _group_session(request: Request, group: str) -> GroupSessionOut:
    described = eval_with_group(request.app.state.course, group)
    session = group_sessions_of(request).session(group)
    return GroupSessionOut(
        group=group,
        state=session.state,
        eval_day=described.date.strftime("%-d %B %Y"),
        changes=changes_from(session.state),
        back_at=session.back_at,
    )


def group_student(record: Record) -> GroupStudentOut:
    return GroupStudentOut(
        github_id=record.student.github_id,
        name=record.student.name,
        solo_session=standing(solo_of(record)),
    )


def _instructor_group_session(
    request: Request, group: str
) -> InstructorGroupSessionOut:
    session = group_sessions_of(request).session(group)
    students = _students_of(request, group)
    store: Store = request.app.state.store
    records = [store.record(student) for student in students]
    in_session = [] if session.state == SessionState.NOT_OPEN else students
    evidence_reading: EvidenceReading = request.app.state.evidence_reading
    return InstructorGroupSessionOut(
        **_group_session(request, group).model_dump(),
        without_question_set=[
            student.name
            for student in in_session
            if session.question_set_version(student.github_id) is None
        ],
        without_evidence_record=[
            student.name
            for student in in_session
            if without_its_facts(evidence_reading.record(student.github_login))
        ],
        students=[group_student(record) for record in records],
    )


def student_session_of(request: Request, student: Student) -> GroupSessionOut:
    shown = _group_session(request, student.group)
    store: Store = request.app.state.store
    record = store.record(student)
    solo = solo_of(record)
    if solo is None:
        return shown
    started = solo.started_at is not None
    if started:
        session = session_of(request, record)
        shown = shown.model_copy(
            update={
                "state": session.state,
                "changes": [],
                "back_at": None,
            }
        )
    day, now = eval_day_of(request), now_of(request)
    solo_session = SoloSessionOut(
        started=started,
        can_start=not started and day.is_today(now),
        day_over=day.is_over(now),
    )
    return shown.model_copy(update={"solo_session": solo_session})


def student_in_open_session(
    request: Request, student: Student = Depends(current_student)
) -> Student:
    eval_with_group(request.app.state.course, student.group)
    store: Store = request.app.state.store
    session = session_of(request, store.record(student))
    if session.state == SessionState.NOT_OPEN:
        raise HTTPException(409, NOT_OPEN)
    if session.state == SessionState.PAUSED:
        raise HTTPException(409, SOLO_PAUSED if session.solo else PAUSED)
    if session.state == SessionState.CLOSED:
        raise HTTPException(409, SOLO_CLOSED if session.solo else CLOSED)
    return student


router = APIRouter()


@router.get("/api/eval/session", tags=["eval"])
def student_session(
    request: Request, student: Student = Depends(current_student)
) -> GroupSessionOut:
    return student_session_of(request, student)


@router.get(
    "/api/instructor/groups",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def group_sessions(request: Request) -> GroupSessionsOut:
    course: Course = request.app.state.course
    return GroupSessionsOut(
        break_after=eval_of(course).break_after,
        groups=[_instructor_group_session(request, group) for group in course.groups],
    )


@router.post(
    "/api/instructor/groups/{group}/{change}",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def change_group_session(
    group: str, change: Change, request: Request, body: ChangeIn | None = None
) -> InstructorGroupSessionOut:
    _group_session(request, group)
    back_at = body.back_at if body else None
    if change == Change.PAUSE and back_at is None:
        raise HTTPException(422, NO_BACK_AT)
    sessions = group_sessions_of(request)
    question_sets = (
        _question_sets_read_again(request, group)
        if change == Change.OPEN
        and change in changes_from(sessions.session(group).state)
        else None
    )
    try:
        sessions.change(
            group,
            change,
            now_of(request),
            back_at=back_at.strftime("%H:%M") if back_at else None,
            question_sets=question_sets,
        )
    except ChangeRefused as refused:
        raise HTTPException(409, str(refused)) from refused
    if change == Change.CLOSE:
        proposals: Proposals = request.app.state.proposals
        proposals.queue_unproposed(_in_the_group_session(request, group))
    return _instructor_group_session(request, group)


def _in_the_group_session(request: Request, group: str) -> list[Student]:
    store: Store = request.app.state.store
    return [
        student
        for student in _students_of(request, group)
        if standing(solo_of(store.record(student))) != SoloStanding.STARTED
    ]


def _students_of(request: Request, group: str) -> list[Student]:
    roster: RosterSource = request.app.state.roster
    return [s for s in roster.current() if s.group == group]


def _question_sets_read_again(request: Request, group: str) -> dict[int, int | None]:
    store: Store = request.app.state.store
    return {
        record.student.github_id: question_set_held_to(record)
        for record in store.read_again(_students_of(request, group))
    }
