from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from app.course import COMPETENCIES
from app.group_session import GroupSession, Pause
from app.store import (
    Entry,
    EvalAnswerPayload,
    EvalQuestionPayload,
    QuestionType,
    Record,
)


class Screen(StrEnum):
    QUESTION = "question"
    BREAK_NEXT = "break-next"
    END = "end"
    NO_QUESTION_SET = "no-question-set"


@dataclass(frozen=True)
class Current:
    question: EvalQuestionPayload
    number: int
    total: int
    version: int


@dataclass(frozen=True)
class Place:
    screen: Screen
    current: Current | None = None
    answers: tuple[Entry[EvalAnswerPayload], ...] = ()


def offered(questions: Sequence[EvalQuestionPayload]) -> list[EvalQuestionPayload]:
    return [q for q in questions if q.type != QuestionType.CHANGED_CONSTRAINT]


def place(record: Record, session: GroupSession, break_after: str) -> Place:
    version = session.question_set_version(record.student.github_id)
    question_set = None if version is None else record.question_set(version)
    if version is None or question_set is None:
        return Place(Screen.NO_QUESTION_SET)
    answers = tuple(
        a
        for a in record.all(EvalAnswerPayload)
        if a.payload.question_set_version == version and not a.payload.follow_up
    )
    answered = {a.payload.question for a in answers}
    questions = offered(question_set.payload.questions)
    for number, question in enumerate(questions, start=1):
        if question.number in answered:
            continue
        current = Current(question, number, len(questions), version)
        reached = {q.competency for q in questions if q.number in answered}
        if _waits_for_the_break(current, reached, answers, session.pauses, break_after):
            return Place(Screen.BREAK_NEXT, current, answers)
        return Place(Screen.QUESTION, current, answers)
    return Place(Screen.END, None, answers)


def _after_the_break(competency: str, break_after: str) -> bool:
    return COMPETENCIES.index(competency) > COMPETENCIES.index(break_after)


def _waits_for_the_break(
    current: Current,
    reached: set[str],
    answers: Sequence[Entry[EvalAnswerPayload]],
    pauses: Sequence[Pause],
    break_after: str,
) -> bool:
    if not _after_the_break(current.question.competency, break_after):
        return False
    if any(_after_the_break(competency, break_after) for competency in reached):
        return False
    entered = min(
        (a.payload.shown_at for a in answers if a.competency == break_after),
        default=None,
    )
    return not any(entered is None or p.started >= entered for p in pauses)


def seconds_spent(
    competency: str,
    answers: Sequence[Entry[EvalAnswerPayload]],
    shown_at: datetime,
    now: datetime,
    pauses: Sequence[Pause],
) -> int:
    spans = [
        (a.payload.shown_at, a.payload.sent_at)
        for a in answers
        if a.competency == competency
    ] + [(shown_at, now)]
    spent = sum(
        (_outside_pauses(start, end, pauses, now) for start, end in spans),
        timedelta(),
    )
    return max(0, int(spent.total_seconds()))


def _outside_pauses(
    start: datetime, end: datetime, pauses: Sequence[Pause], now: datetime
) -> timedelta:
    paused = timedelta()
    for pause in pauses:
        overlap = min(end, pause.ended or now) - max(start, pause.started)
        paused += max(overlap, timedelta())
    return max(end - start - paused, timedelta())
