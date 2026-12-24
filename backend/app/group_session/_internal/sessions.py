from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from fastapi import HTTPException, Request

from app.course import Course, Eval
from app.proposals import Proposals
from app.store import Record

from .solo import EvalDay, SoloSessions, as_session, solo_of, solo_state
from .states import GroupSession, GroupSessions, SessionState

NO_EVAL = "This Course has no Eval."
NO_SUCH_GROUP = "This Course has no such Group."


def group_sessions_of(request: Request) -> GroupSessions:
    sessions: GroupSessions = request.app.state.group_sessions
    return sessions


def solo_sessions_of(request: Request) -> SoloSessions:
    sessions: SoloSessions = request.app.state.solo_sessions
    return sessions


def now_of(request: Request) -> datetime:
    clock: Callable[[], datetime] = request.app.state.clock
    return clock()


def eval_of(course: Course) -> Eval:
    if course.eval is None:
        raise HTTPException(404, NO_EVAL)
    return course.eval


def eval_with_group(course: Course, group: str) -> Eval:
    described = eval_of(course)
    if group not in course.groups:
        raise HTTPException(404, NO_SUCH_GROUP)
    return described


def eval_day_of(request: Request) -> EvalDay:
    course: Course = request.app.state.course
    return EvalDay(eval_of(course).date, course.calendar.time_zone)


def may_start_alone(request: Request, record: Record) -> bool:
    solo = solo_of(record)
    return (
        solo is not None
        and solo.started_at is None
        and not eval_day_of(request).is_over(now_of(request))
    )


def session_of(request: Request, record: Record) -> GroupSession:
    solo = solo_of(record)
    if solo is None or solo.started_at is None:
        return group_sessions_of(request).session(record.student.group)
    state = solo_state(solo, eval_day_of(request), now_of(request))
    session = as_session(record, solo, state)
    if session.state == SessionState.CLOSED and solo_sessions_of(request).closes_now(
        record.student
    ):
        proposals: Proposals = request.app.state.proposals
        proposals.queue_unproposed([record.student])
    return session
