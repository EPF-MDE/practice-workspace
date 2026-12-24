from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import NamedTuple

from pydantic import BaseModel

from app.closing import Scale
from app.group_session import GroupSession, SessionState
from app.store import Record

from .rows import OnTheSet

type PointKey = tuple[str, str]


class MissedPointOut(BaseModel):
    competency: str
    point: str
    students: int


class DebriefOut(BaseModel):
    points: list[MissedPointOut]
    pending: int


class ProposedLevel(NamedTuple):
    level: str
    reading_day: str | None


class StudentsLevels(NamedTuple):
    levels: dict[PointKey, ProposedLevel]
    pending: int
    pending_on_a_point: Counter[PointKey]


def debrief_is_due(
    session: GroupSession, length: timedelta, before_the_end: timedelta, now: datetime
) -> bool:
    if session.state == SessionState.CLOSED:
        return True
    ends_at = session.ends_at(length, now)
    return ends_at is not None and now >= ends_at - before_the_end


def debrief(records: Iterable[tuple[Record, int | None]], scale: Scale) -> DebriefOut:
    missed: Counter[PointKey] = Counter()
    pending = 0
    for record, version in records:
        kept = students_levels(record, version, scale)
        missed.update(
            point
            for point, (level, reading_day) in kept.levels.items()
            if _missed(level, reading_day, scale)
        )
        pending += kept.pending
    return DebriefOut(
        points=[
            MissedPointOut(competency=competency, point=point, students=students)
            for (competency, point), students in sorted(
                missed.items(), key=lambda item: (-item[1], item[0])
            )
        ],
        pending=pending,
    )


def students_levels(
    record: Record, version: int | None, scale: Scale
) -> StudentsLevels:
    on_the_set = OnTheSet.of(record, version, scale)
    if on_the_set is None:
        return StudentsLevels({}, 0, Counter())
    levels: dict[PointKey, ProposedLevel] = {}
    pending = 0
    pending_on_a_point: Counter[PointKey] = Counter()
    for question, _ in on_the_set.answered:
        proposal, follow_up_pending = on_the_set.deciding(question.number)
        pending += (proposal is None) + follow_up_pending
        if question.type.takes_a_verdict:
            continue
        point = (question.competency, question.point)
        if proposal is None:
            pending_on_a_point[point] += 1
        if proposal is None or proposal.level is None:
            continue
        levels[point] = ProposedLevel(
            proposal.level, on_the_set.reading.level_of(question)
        )
    return StudentsLevels(levels, pending, pending_on_a_point)


def _missed(level: str, reading_day: str | None, scale: Scale) -> bool:
    if level == scale.levels[0].id:
        return True
    if reading_day is None:
        return False
    difference = scale.compare(level, reading_day)
    return difference is not None and difference < 0
