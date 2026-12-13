from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.auth import current_instructor
from app.course import Course, Eval
from app.eval_path import EvalPaths, progress
from app.group_session import GroupSessions, SessionState
from app.roster import RosterSource
from app.store import Store

from .rows import RowOut, not_started, row

NO_EVAL = "This Course has no Eval."
NO_SUCH_GROUP = "This Course has no such Group."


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
    described = _eval_of(course)
    if course.eval_opens_at(group) is None:
        raise HTTPException(404, NO_SUCH_GROUP)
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
                session.question_set_version(student.github_id),
                progress(record, session, described.break_after, paths, now),
                course.scale,
                dict(described.minutes),
            )
        )
    return DashboardOut(group=group, state=session.state, rows=rows)


def _eval_of(course: Course) -> Eval:
    if course.eval is None:
        raise HTTPException(404, NO_EVAL)
    return course.eval
