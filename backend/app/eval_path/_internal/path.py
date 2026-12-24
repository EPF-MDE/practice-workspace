from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Protocol

from app.course import COMPETENCIES
from app.follow_up import FollowUp, follow_up
from app.group_session import GroupSession, Pause
from app.store import (
    DefocusPayload,
    Entry,
    EvalAnswerPayload,
    EvalQuestionPayload,
    Record,
)

ASKS_WHY_FROM_SECONDS = 5


class Span(Protocol):
    @property
    def started(self) -> datetime: ...

    @property
    def ended(self) -> datetime | None: ...


class Screen(StrEnum):
    RULES = "rules"
    SAMPLE = "sample"
    QUESTION = "question"
    BREAK_NEXT = "break-next"
    BREAK_OFFERED = "break-offered"
    END = "end"
    NO_QUESTION_SET = "no-question-set"


BEFORE_THE_FIRST_QUESTION = (Screen.RULES, Screen.SAMPLE)


class Asked(StrEnum):
    QUESTION = "question"
    FOLLOW_UP = "follow-up"


@dataclass(frozen=True)
class Current:
    question: EvalQuestionPayload
    number: int
    total: int
    version: int
    follow_up: FollowUp | None = None

    @property
    def asked(self) -> Asked:
        return Asked.QUESTION if self.follow_up is None else Asked.FOLLOW_UP

    @property
    def wording(self) -> str:
        return (
            self.question.wording if self.follow_up is None else self.follow_up.wording
        )

    @property
    def link(self) -> str | None:
        return None if self.follow_up is None else self.follow_up.link

    @property
    def calls_for_a_link(self) -> bool:
        return self.follow_up is not None or self.question.type.calls_for_a_link


@dataclass(frozen=True)
class Place:
    screen: Screen
    current: Current | None = None
    answers: tuple[Entry[EvalAnswerPayload], ...] = ()


def place(
    record: Record,
    session: GroupSession,
    break_after: str,
    passed: frozenset[Screen],
) -> Place:
    version = session.question_set_version(record.student.github_id)
    question_set = None if version is None else record.question_set(version)
    if version is None or question_set is None:
        return Place(Screen.NO_QUESTION_SET)
    stored = record.all(EvalAnswerPayload)
    if not stored:
        before = next((s for s in BEFORE_THE_FIRST_QUESTION if s not in passed), None)
        if before is not None:
            return Place(before)
    answers = tuple(a for a in stored if a.payload.question_set_version == version)
    first = {a.payload.question: a.payload for a in answers if not a.payload.follow_up}
    followed = {a.payload.question for a in answers if a.payload.follow_up}
    questions = question_set.payload.questions
    for number, question in enumerate(questions, start=1):
        current = Current(question, number, len(questions), version)
        sent = first.get(question.number)
        if sent is None:
            reached = {q.competency for q in questions if q.number in first}
            if not session.solo and _waits_for_the_break(
                current, reached, answers, session.pauses, break_after
            ):
                return Place(Screen.BREAK_NEXT, current, answers)
            return Place(Screen.QUESTION, current, answers)
        shown = follow_up(question, sent, record)
        if shown is not None and question.number not in followed:
            return Place(Screen.QUESTION, replace(current, follow_up=shown), answers)
    return Place(Screen.END, None, answers)


def with_the_break_offered(
    found: Place,
    session: GroupSession,
    shown_at: Callable[[Current], datetime | None],
) -> Place:
    current = found.current
    if (
        not session.solo
        or session.pauses
        or found.screen != Screen.QUESTION
        or current is None
        or current.follow_up is not None
        or shown_at(current) is not None
    ):
        return found
    competencies = {a.competency for a in found.answers}
    if not competencies or current.question.competency in competencies:
        return found
    return replace(found, screen=Screen.BREAK_OFFERED)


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
        (time_not_covered(start, end, pauses, now) for start, end in spans),
        timedelta(),
    )
    return max(0, int(spent.total_seconds()))


def time_not_covered(
    start: datetime, end: datetime, spans: Sequence[Span], now: datetime
) -> timedelta:
    covered = timedelta()
    reached = start
    for started, ended in sorted((s.started, s.ended or now) for s in spans):
        overlap = min(end, ended) - max(reached, started)
        covered += max(overlap, timedelta())
        reached = max(reached, ended)
    return max(end - start - covered, timedelta())


def waiting_for_reason(defocus: Sequence[DefocusPayload]) -> int | None:
    return next(
        (
            index
            for index, d in enumerate(defocus)
            if d.seconds >= ASKS_WHY_FROM_SECONDS and not d.reason.strip()
        ),
        None,
    )
