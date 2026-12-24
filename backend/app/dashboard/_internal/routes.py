from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Annotated, NamedTuple

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from app.auth import current_instructor
from app.course import Course
from app.eval_path import EvalPaths, Progress, Screen, progress
from app.group_session import (
    GroupSession,
    GroupSessions,
    SessionState,
    eval_with_group,
    session_of,
)
from app.proposals import Proposals, ProposalsStatus
from app.roster import RosterSource, Student
from app.settings import Settings
from app.store import DeskNotePayload, Record, Store

from .call_list import CallListOut, call_list
from .debrief import DebriefOut, debrief, debrief_is_due
from .debrief_view import DebriefViewOut, levels_per_point
from .detail import StudentDetailOut, detail
from .rows import OnTheSet, RowOut, not_started, row


class DashboardOut(BaseModel):
    group: str
    state: SessionState
    proposals: ProposalsStatus
    call_list: CallListOut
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
    sessions: GroupSessions = request.app.state.group_sessions
    group_session = sessions.session(group)
    paths: EvalPaths = request.app.state.eval_paths
    proposals: Proposals = request.app.state.proposals
    now = _now(request)
    followed = _followed(request, group)
    return DashboardOut(
        group=group,
        state=group_session.state,
        proposals=proposals.status((it.record for it in followed), now),
        call_list=call_list(
            ((it.record, it.session) for it in followed),
            paths.at_the_desk,
            course.scale,
        ),
        rows=[
            _row(it, course, described.minutes, paths.at_the_desk(it.record.student))
            for it in followed
        ],
        debrief=debrief(
            ((it.record, it.counted_version) for it in followed), course.scale
        )
        if _debrief_is_due(request, group_session, described.minutes, now)
        else None,
    )


class _Followed(NamedTuple):
    record: Record
    session: GroupSession
    progress: Progress

    @property
    def counted_version(self) -> int | None:
        if self.session.solo and self.progress.screen != Screen.END:
            return None
        return self.session.question_set_version(self.record.student.github_id)


def _followed(request: Request, group: str) -> list[_Followed]:
    course: Course = request.app.state.course
    described = eval_with_group(course, group)
    roster: RosterSource = request.app.state.roster
    store: Store = request.app.state.store
    paths: EvalPaths = request.app.state.eval_paths
    now = _now(request)
    followed = []
    for student in roster.current():
        if student.group != group:
            continue
        record = store.record(student)
        session = session_of(request, record)
        found = progress(record, session, described.break_after, paths, now)
        followed.append(_Followed(record, session, found))
    return followed


def _row(
    followed: _Followed, course: Course, minutes: Mapping[str, int], at_the_desk: bool
) -> RowOut:
    student = followed.record.student
    if followed.session.state == SessionState.NOT_OPEN:
        return not_started(student, at_the_desk)
    shown = row(
        followed.record, followed.progress, course.scale, dict(minutes), at_the_desk
    )
    return shown.model_copy(update={"solo_session": followed.session.solo})


def _now(request: Request) -> datetime:
    clock: Callable[[], datetime] = request.app.state.clock
    return clock()


NOT_DUE = "The Debrief is not due yet: it is once the session's last minutes start."


@router.get(
    "/api/instructor/groups/{group}/debrief",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def debrief_view(group: str, request: Request) -> DebriefViewOut:
    course: Course = request.app.state.course
    described = eval_with_group(course, group)
    sessions: GroupSessions = request.app.state.group_sessions
    session = sessions.session(group)
    if not _debrief_is_due(request, session, described.minutes, _now(request)):
        raise HTTPException(409, NOT_DUE)
    return levels_per_point(
        course,
        group,
        ((it.record, it.counted_version) for it in _followed(request, group)),
    )


def _debrief_is_due(
    request: Request, session: GroupSession, minutes: Mapping[str, int], now: datetime
) -> bool:
    settings: Settings = request.app.state.settings
    return debrief_is_due(
        session,
        timedelta(minutes=sum(minutes.values())),
        timedelta(minutes=settings.debrief_minutes_before_the_end),
        now,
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
    paths: EvalPaths = request.app.state.eval_paths
    record = store.record(student)
    return detail(
        record,
        session_of(request, record).question_set_version(student.github_id),
        course,
        eval_with_group(course, group),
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
    record = store.record(student)
    version = session_of(request, record).question_set_version(github_id)
    course: Course = request.app.state.course
    on_the_set = OnTheSet.of(record, version, course.scale)
    answered = (
        None if on_the_set is None else on_the_set.answer(note.question, note.follow_up)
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
