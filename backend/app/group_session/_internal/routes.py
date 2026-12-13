from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.auth import current_instructor, current_student
from app.course import Course, Eval
from app.evidence_reading import EvidenceReading, without_its_facts
from app.proposals import Proposals
from app.roster import RosterSource, Student
from app.store import EvalAnswerPayload, Record, Store

from .states import (
    Change,
    ChangeRefused,
    GroupSessions,
    SessionState,
    changes_from,
)

NO_EVAL = "This Course has no Eval."
NO_SUCH_GROUP = "This Course has no such Group."
PAUSED = "Your Group's session is paused: it resumes when the Instructor says so."
CLOSED = "Your Group's session is closed."
NO_BACK_AT = "Say when the Group is back from the break, as HH:MM."


class GroupSessionOut(BaseModel):
    group: str
    state: SessionState
    opens_at: str
    changes: list[Change]
    back_at: str | None


class InstructorGroupSessionOut(GroupSessionOut):
    without_question_set: list[str]
    without_evidence_record: list[str]


class GroupSessionsOut(BaseModel):
    break_after: str
    groups: list[InstructorGroupSessionOut]


class ChangeIn(BaseModel):
    back_at: time | None = None


def _sessions(request: Request) -> GroupSessions:
    sessions: GroupSessions = request.app.state.group_sessions
    return sessions


def _course_with_eval(request: Request) -> Course:
    course: Course = request.app.state.course
    _eval_of(course)
    return course


def _eval_of(course: Course) -> Eval:
    if course.eval is None:
        raise HTTPException(404, NO_EVAL)
    return course.eval


def eval_with_group(course: Course, group: str) -> Eval:
    described = _eval_of(course)
    if course.eval_opens_at(group) is None:
        raise HTTPException(404, NO_SUCH_GROUP)
    return described


def _group_session(request: Request, group: str) -> GroupSessionOut:
    course = _course_with_eval(request)
    opens_at = course.eval_opens_at(group)
    if opens_at is None:
        raise HTTPException(404, NO_SUCH_GROUP)
    session = _sessions(request).session(group)
    return GroupSessionOut(
        group=group,
        state=session.state,
        opens_at=course.calendar.in_course_time(opens_at),
        changes=changes_from(session.state),
        back_at=session.back_at,
    )


def _instructor_group_session(
    request: Request, group: str
) -> InstructorGroupSessionOut:
    session = _sessions(request).session(group)
    students = (
        [] if session.state == SessionState.NOT_OPEN else _students_of(request, group)
    )
    evidence_reading: EvidenceReading = request.app.state.evidence_reading
    return InstructorGroupSessionOut(
        **_group_session(request, group).model_dump(),
        without_question_set=[
            student.name
            for student in students
            if session.question_set_version(student.github_id) is None
        ],
        without_evidence_record=[
            student.name
            for student in students
            if without_its_facts(evidence_reading.record(student.github_login))
        ],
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


@router.get(
    "/api/instructor/groups",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def group_sessions(request: Request) -> GroupSessionsOut:
    course = _course_with_eval(request)
    return GroupSessionsOut(
        break_after=_eval_of(course).break_after,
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
    question_sets = (
        _question_sets_read_again(request, group)
        if change == Change.OPEN
        and change in changes_from(_sessions(request).session(group).state)
        else None
    )
    clock: Callable[[], datetime] = request.app.state.clock
    try:
        _sessions(request).change(
            group,
            change,
            clock(),
            back_at=back_at.strftime("%H:%M") if back_at else None,
            question_sets=question_sets,
        )
    except ChangeRefused as refused:
        raise HTTPException(409, str(refused)) from refused
    if change == Change.CLOSE:
        proposals: Proposals = request.app.state.proposals
        proposals.queue_unproposed(_students_of(request, group))
    return _instructor_group_session(request, group)


def _students_of(request: Request, group: str) -> list[Student]:
    roster: RosterSource = request.app.state.roster
    return [s for s in roster.current() if s.group == group]


def _question_sets_read_again(request: Request, group: str) -> dict[int, int | None]:
    store: Store = request.app.state.store
    return {
        record.student.github_id: _question_set_held_to(record)
        for record in store.read_again(_students_of(request, group))
    }


def _question_set_held_to(record: Record) -> int | None:
    answers = record.all(EvalAnswerPayload)
    if answers:
        return answers[-1].payload.question_set_version
    newest = record.question_set()
    return None if newest is None else newest.version
