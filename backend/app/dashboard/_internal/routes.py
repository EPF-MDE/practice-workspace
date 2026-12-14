from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from app.auth import current_instructor
from app.course import Course
from app.eval_path import EvalPaths, progress
from app.group_session import GroupSessions, SessionState, eval_with_group
from app.roster import RosterSource, Student
from app.settings import Settings
from app.store import DeskNotePayload, EvalAnswerPayload, Store

from .debrief import DebriefOut, debrief, debrief_is_due
from .detail import StudentDetailOut, answer_of, detail
from .rows import RowOut, not_started, on_the_set, row


class DashboardOut(BaseModel):
    group: str
    state: SessionState
    rows: list[RowOut]
    debrief: DebriefOut | None = None


router = APIRouter()


@router.get(
    "/api/instructor/groups/{group}/dashboard",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def dashboard(group: str, request: Request) -> DashboardOut:
    course: Course = request.app.state.course
    described = eval_with_group(course, group)
    roster: RosterSource = request.app.state.roster
    students = [s for s in roster.current() if s.group == group]
    sessions: GroupSessions = request.app.state.group_sessions
    session = sessions.session(group)
    paths: EvalPaths = request.app.state.eval_paths
    if session.state == SessionState.NOT_OPEN:
        return DashboardOut(
            group=group,
            state=session.state,
            rows=[
                not_started(student, paths.at_the_desk(student)) for student in students
            ],
        )
    store: Store = request.app.state.store
    clock: Callable[[], datetime] = request.app.state.clock
    now = clock()
    records = [store.record(student) for student in students]
    settings: Settings = request.app.state.settings
    return DashboardOut(
        group=group,
        state=session.state,
        rows=[
            row(
                record,
                progress(record, session, described.break_after, paths, now),
                course.scale,
                dict(described.minutes),
                paths.at_the_desk(record.student),
            )
            for record in records
        ],
        debrief=debrief(
            (
                (record, session.question_set_version(record.student.github_id))
                for record in records
            ),
            course.scale,
        )
        if debrief_is_due(
            session,
            timedelta(minutes=sum(described.minutes.values())),
            timedelta(minutes=settings.debrief_minutes_before_the_end),
            now,
        )
        else None,
    )


NOT_IN_THE_GROUP = "No Student of this Group has this GitHub id."
NO_SUCH_ANSWER = "This Student sent no such answer: a desk note is tied to one."


NoteText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DeskNoteIn(BaseModel):
    question: int
    follow_up: bool = False
    asked: NoteText
    settled_by: NoteText


def _student_of(request: Request, group: str, github_id: int) -> Student:
    eval_with_group(request.app.state.course, group)
    roster: RosterSource = request.app.state.roster
    found = roster.current().find(github_id)
    if found is None or found.group != group:
        raise HTTPException(404, NOT_IN_THE_GROUP)
    return found


def _detail(request: Request, group: str, student: Student) -> StudentDetailOut:
    course: Course = request.app.state.course
    store: Store = request.app.state.store
    sessions: GroupSessions = request.app.state.group_sessions
    paths: EvalPaths = request.app.state.eval_paths
    return detail(
        store.record(student),
        sessions.session(group).question_set_version(student.github_id),
        course.scale,
        paths.at_the_desk(student),
    )


@router.get(
    "/api/instructor/groups/{group}/students/{github_id}",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def student_detail(group: str, github_id: int, request: Request) -> StudentDetailOut:
    return _detail(request, group, _student_of(request, group, github_id))


@router.post(
    "/api/instructor/groups/{group}/students/{github_id}/desk-notes",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def save_desk_note(
    group: str, github_id: int, note: DeskNoteIn, request: Request
) -> StudentDetailOut:
    student = _student_of(request, group, github_id)
    store: Store = request.app.state.store
    sessions: GroupSessions = request.app.state.group_sessions
    version = sessions.session(group).question_set_version(github_id)
    answered = (
        None
        if version is None
        else answer_of(
            on_the_set(store.record(student), EvalAnswerPayload, version),
            note.question,
            note.follow_up,
        )
    )
    if version is None or answered is None or answered.competency is None:
        raise HTTPException(404, NO_SUCH_ANSWER)
    store.send_desk_note(
        student,
        answered.competency,
        DeskNotePayload(
            question_set_version=version,
            question=note.question,
            follow_up=note.follow_up,
            asked=note.asked,
            settled_by=note.settled_by,
        ),
    )
    return _detail(request, group, student)
