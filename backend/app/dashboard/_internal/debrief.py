from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timedelta

from pydantic import BaseModel

from app.closing import Scale
from app.group_session import GroupSession, SessionState
from app.store import EvalAnswerPayload, ProposalPayload, Record

from .rows import Reading, deciding, on_the_set


class MissedPointOut(BaseModel):
    competency: str
    point: str
    students: int


class DebriefOut(BaseModel):
    points: list[MissedPointOut]
    pending: int


def debrief_is_due(
    session: GroupSession, length: timedelta, before_the_end: timedelta, now: datetime
) -> bool:
    if session.state == SessionState.CLOSED:
        return True
    ends_at = session.ends_at(length, now)
    return ends_at is not None and now >= ends_at - before_the_end


def debrief(records: Iterable[tuple[Record, int | None]], scale: Scale) -> DebriefOut:
    missed: Counter[tuple[str, str]] = Counter()
    pending = 0
    for record, version in records:
        missed_by_one, pending_of_one = _missed_and_pending(record, version, scale)
        missed.update(missed_by_one)
        pending += pending_of_one
    return DebriefOut(
        points=[
            MissedPointOut(competency=competency, point=point, students=students)
            for (competency, point), students in sorted(
                missed.items(), key=lambda item: (-item[1], item[0])
            )
        ],
        pending=pending,
    )


def _missed_and_pending(
    record: Record, version: int | None, scale: Scale
) -> tuple[set[tuple[str, str]], int]:
    question_set = None if version is None else record.question_set(version)
    if version is None or question_set is None:
        return set(), 0
    answers = on_the_set(record, EvalAnswerPayload, version)
    proposals = on_the_set(record, ProposalPayload, version)
    evidence = record.evidence_record()
    reading = Reading(None if evidence is None else evidence.payload, scale)
    answered = {a.payload.question for a in answers if not a.payload.follow_up}
    levels: dict[tuple[str, str], bool] = {}
    pending = 0
    for question in question_set.payload.questions:
        if question.number not in answered:
            continue
        proposal, follow_up_pending = deciding(question, answers, proposals)
        pending += (proposal is None) + follow_up_pending
        if question.type.takes_a_verdict:
            continue
        if proposal is None or proposal.level is None or question.point is None:
            continue
        reading_day = reading.level_of(question)
        levels[(question.competency, question.point)] = _missed(
            proposal.level, reading_day, scale
        )
    return {point for point, was_missed in levels.items() if was_missed}, pending


def _missed(level: str, reading_day: str | None, scale: Scale) -> bool:
    if level == scale.levels[0].id:
        return True
    if reading_day is None:
        return False
    difference = scale.compare(level, reading_day)
    return difference is not None and difference < 0
