from __future__ import annotations

import math
from collections.abc import Callable
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.auth import current_instructor
from app.group_session import GroupSession, student_in_open_session
from app.roster import RosterSource, Student
from app.store import DefocusPayload, EvalAnswerPayload, Store

from .memory import EvalPaths, OpenInAnotherPage
from .path import Current, Screen, Span, time_not_covered, waiting_for_reason
from .routes import now_of, paths_of, place_of

LONGEST_AWAY_SECONDS = 24 * 60 * 60
NOTHING_TO_EXPLAIN = "No time outside the Eval is waiting for its reason."
NO_REASON = "Say why you left the Eval."
NOT_ON_THE_ROSTER = "No Student on the Roster has this GitHub id."
OPEN_IN_ANOTHER_PAGE = (
    "The Eval is open in another tab or window: go on there. "
    "Once that one is closed, this one takes over within a minute."
)


class DefocusOut(BaseModel):
    asks_why_seconds: int | None
    seconds_away: int


class FromPage(BaseModel):
    page: str = Field(min_length=1, max_length=64)


class BackIn(FromPage):
    seconds_since_back: float = Field(default=0, ge=0, le=LONGEST_AWAY_SECONDS)


class HeartbeatIn(BackIn):
    from_last_heartbeat: bool = False


class AwayIn(BackIn):
    seconds: float = Field(ge=0, le=LONGEST_AWAY_SECONDS)


class ReasonIn(FromPage):
    reason: str


class AtTheDeskIn(BaseModel):
    at_the_desk: bool


class AtTheDeskOut(BaseModel):
    at_the_desk: bool


class AnsweredDefocusOut(BaseModel):
    question: int
    follow_up: bool
    defocus: list[DefocusPayload]


router = APIRouter()


def _beat(
    request: Request, student: Student, page: str, now: datetime
) -> datetime | None:
    try:
        return paths_of(request).heartbeat(student, page, now)
    except OpenInAnotherPage:
        raise HTTPException(423, OPEN_IN_ANOTHER_PAGE) from None


def _shown(request: Request, student: Student) -> tuple[Current | None, GroupSession]:
    found, session = place_of(request, student)
    shown = found.current if found.screen == Screen.QUESTION else None
    return shown, session


def _out(paths: EvalPaths, student: Student, current: Current | None) -> DefocusOut:
    if current is None:
        return DefocusOut(asks_why_seconds=None, seconds_away=0)
    defocus = paths.defocus(student, current)
    waiting = waiting_for_reason(defocus)
    return DefocusOut(
        asks_why_seconds=None if waiting is None else defocus[waiting].seconds,
        seconds_away=sum(d.seconds for d in defocus),
    )


def _nearest_second(away: timedelta) -> int:
    return math.floor(away.total_seconds() + 0.5)


def _up_to_the_second(away: timedelta) -> int:
    return math.ceil(away.total_seconds())


def _count(
    request: Request,
    student: Student,
    away_span: tuple[datetime, datetime],
    now: datetime,
    whole: Callable[[timedelta], int],
) -> DefocusOut:
    paths = paths_of(request)
    current, session = _shown(request, student)
    if current is not None:
        suspended: list[Span] = [*session.pauses, *paths.desk_spans(student)]
        left, back = away_span
        seconds = whole(time_not_covered(left, back, suspended, now))
        if seconds > 0:
            paths.add_defocus(student, current, DefocusPayload(seconds=seconds))
    return _out(paths, student, current)


@router.post("/api/eval/heartbeat", tags=["eval"])
def heartbeat(
    beat: HeartbeatIn,
    request: Request,
    student: Student = Depends(student_in_open_session),
) -> DefocusOut:
    now = now_of(request)
    last = _beat(request, student, beat.page, now)
    if beat.from_last_heartbeat and last is not None:
        current, _ = _shown(request, student)
        shown_at = (
            None if current is None else paths_of(request).shown(student, current)
        )
        since = last if shown_at is None else max(last, shown_at)
        back = now - timedelta(seconds=beat.seconds_since_back)
        return _count(request, student, (since, back), now, _up_to_the_second)
    return _out(paths_of(request), student, _shown(request, student)[0])


@router.post("/api/eval/defocus", tags=["eval"])
def end_defocus(
    away: AwayIn,
    request: Request,
    student: Student = Depends(student_in_open_session),
) -> DefocusOut:
    now = now_of(request)
    _beat(request, student, away.page, now)
    back = now - timedelta(seconds=away.seconds_since_back)
    left = back - timedelta(seconds=away.seconds)
    return _count(request, student, (left, back), now, _nearest_second)


@router.post("/api/eval/defocus/reason", tags=["eval"])
def explain_defocus(
    said: ReasonIn,
    request: Request,
    student: Student = Depends(student_in_open_session),
) -> DefocusOut:
    if not said.reason.strip():
        raise HTTPException(422, NO_REASON)
    _beat(request, student, said.page, now_of(request))
    paths = paths_of(request)
    current, _ = _shown(request, student)
    waiting = (
        None if current is None else waiting_for_reason(paths.defocus(student, current))
    )
    if current is None or waiting is None:
        raise HTTPException(409, NOTHING_TO_EXPLAIN)
    paths.explain(student, current, waiting, said.reason.strip())
    return _out(paths, student, current)


def _on_the_roster(request: Request, github_id: int) -> Student:
    roster: RosterSource = request.app.state.roster
    found = roster.current().find(github_id)
    if found is None:
        raise HTTPException(404, NOT_ON_THE_ROSTER)
    return found


@router.put(
    "/api/instructor/students/{github_id}/at-the-desk",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def mark_at_the_desk(
    github_id: int, mark: AtTheDeskIn, request: Request
) -> AtTheDeskOut:
    student = _on_the_roster(request, github_id)
    paths_of(request).mark_at_the_desk(student, mark.at_the_desk, now_of(request))
    return AtTheDeskOut(at_the_desk=paths_of(request).at_the_desk(student))


@router.get(
    "/api/instructor/students/{github_id}/defocus",
    tags=["instructor"],
    dependencies=[Depends(current_instructor)],
)
def answered_defocus(github_id: int, request: Request) -> list[AnsweredDefocusOut]:
    store: Store = request.app.state.store
    record = store.record(_on_the_roster(request, github_id))
    return [
        AnsweredDefocusOut(
            question=a.payload.question,
            follow_up=a.payload.follow_up,
            defocus=a.payload.defocus,
        )
        for a in record.all(EvalAnswerPayload)
    ]
