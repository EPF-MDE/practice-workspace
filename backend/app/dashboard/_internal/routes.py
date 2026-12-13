from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.auth import current_instructor
from app.course import Course
from app.eval_path import EvalPaths, progress
from app.group_session import GroupSessions, SessionState, eval_with_group
from app.roster import RosterSource
from app.store import Store

from .rows import RowOut, not_started, row


class DashboardOut(BaseModel):
    group: str
    state: SessionState
    rows: list[RowOut]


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
    if session.state == SessionState.NOT_OPEN:
        return DashboardOut(
            group=group,
            state=session.state,
            rows=[not_started(student) for student in students],
        )
    store: Store = request.app.state.store
    paths: EvalPaths = request.app.state.eval_paths
    clock: Callable[[], datetime] = request.app.state.clock
    now = clock()
    rows = []
    for student in students:
        record = store.record(student)
        rows.append(
            row(
                record,
                progress(record, session, described.break_after, paths, now),
                course.scale,
                dict(described.minutes),
            )
        )
    return DashboardOut(group=group, state=session.state, rows=rows)
