from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from enum import StrEnum
from typing import NamedTuple

from pydantic import BaseModel

from app.closing import Scale
from app.group_session import GroupSession
from app.roster import Student
from app.store import Record, Verdict

from .detail import to_ask_at_the_desk
from .rows import AgainstReadingDay, OnTheSet, PointOut


class CallReason(StrEnum):
    NO_QUESTION_SET = "no-question-set"
    STRONG_AFTER_DEFOCUS = "strong-after-defocus"
    BORDERLINE = "borderline"
    NOT_JUSTIFIED = "not-justified"
    BELOW_READING_DAY = "below-reading-day"


_MOST_URGENT_FIRST = tuple(CallReason)

_A_POINT_CALLS: dict[CallReason, Callable[[PointOut], bool]] = {
    CallReason.STRONG_AFTER_DEFOCUS: lambda point: point.strong_after_defocus,
    CallReason.BORDERLINE: lambda point: point.borderline,
    CallReason.NOT_JUSTIFIED: lambda point: point.verdict == Verdict.NOT_YET,
    CallReason.BELOW_READING_DAY: lambda point: (
        point.against_reading_day == AgainstReadingDay.BELOW
    ),
}


class CallOut(BaseModel):
    reason: CallReason
    point: PointOut | None = None
    to_ask_at_the_desk: str | None = None


class StudentToCallOut(BaseModel):
    name: str
    github_id: int
    call: CallOut


class StudentAtTheDeskOut(BaseModel):
    name: str
    github_id: int
    call: CallOut | None = None


class CallListOut(BaseModel):
    at_the_desk: list[StudentAtTheDeskOut]
    to_call: list[StudentToCallOut]


class _Call(NamedTuple):
    out: CallOut
    since: datetime

    @property
    def turn(self) -> tuple[int, datetime]:
        return _MOST_URGENT_FIRST.index(self.out.reason), self.since


def call_list(
    group: Iterable[tuple[Record, GroupSession]],
    at_the_desk: Callable[[Student], bool],
    scale: Scale,
) -> CallListOut:
    there: list[StudentAtTheDeskOut] = []
    to_call: list[tuple[Student, _Call]] = []
    for record, session in group:
        student = record.student
        first = min(
            _calls(record, session, scale), key=lambda call: call.turn, default=None
        )
        if at_the_desk(student):
            there.append(
                StudentAtTheDeskOut(
                    name=student.name,
                    github_id=student.github_id,
                    call=None if first is None else first.out,
                )
            )
        elif first is not None:
            to_call.append((student, first))
    return CallListOut(
        at_the_desk=there,
        to_call=[
            StudentToCallOut(
                name=student.name, github_id=student.github_id, call=call.out
            )
            for student, call in sorted(to_call, key=lambda it: it[1].turn)
        ],
    )


def _calls(record: Record, session: GroupSession, scale: Scale) -> Iterator[_Call]:
    if session.opened_at is None:
        return
    version = session.question_set_version(record.student.github_id)
    on_the_set = OnTheSet.of(record, version, scale)
    if on_the_set is None:
        yield _Call(CallOut(reason=CallReason.NO_QUESTION_SET), session.opened_at)
        return
    for question, answer in on_the_set.answered:
        if on_the_set.settled_at_the_desk(question.number):
            continue
        point = on_the_set.point_of(question)
        for reason, calls in _A_POINT_CALLS.items():
            if calls(point):
                to_ask = to_ask_at_the_desk(question, answer, record)
                yield _Call(
                    CallOut(reason=reason, point=point, to_ask_at_the_desk=to_ask),
                    answer.sent_at,
                )
