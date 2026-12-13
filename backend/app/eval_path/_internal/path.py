from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Protocol

from app.course import COMPETENCIES
from app.group_session import GroupSession, Pause
from app.store import (
    DefocusPayload,
    Entry,
    EvalAnswerPayload,
    EvalQuestionPayload,
    QuestionType,
    Record,
    SelfAssessmentPayload,
)

ASKS_WHY_FROM_SECONDS = 5


class Span(Protocol):
    @property
    def started(self) -> datetime: ...

    @property
    def ended(self) -> datetime | None: ...


class Screen(StrEnum):
    QUESTION = "question"
    BREAK_NEXT = "break-next"
    CHANGED_CONSTRAINT_OR_FINISH = "changed-constraint-or-finish"
    END = "end"
    NO_QUESTION_SET = "no-question-set"


class Choice(StrEnum):
    CHANGED_CONSTRAINT = "changed-constraint"
    FINISH = "finish"


class Asked(StrEnum):
    QUESTION = "question"
    FOLLOW_UP = "follow-up"
    CHANGED_CONSTRAINT = "changed-constraint"


@dataclass(frozen=True)
class FollowUp:
    wording: str
    link: str


@dataclass(frozen=True)
class Current:
    question: EvalQuestionPayload
    number: int
    total: int
    version: int
    follow_up: FollowUp | None = None

    @property
    def asked(self) -> Asked:
        if self.follow_up is not None:
            return Asked.FOLLOW_UP
        if self.question.type == QuestionType.CHANGED_CONSTRAINT:
            return Asked.CHANGED_CONSTRAINT
        return Asked.QUESTION

    @property
    def wording(self) -> str:
        return (
            self.question.wording if self.follow_up is None else self.follow_up.wording
        )

    @property
    def link(self) -> str | None:
        return None if self.follow_up is None else self.follow_up.link


@dataclass(frozen=True)
class Place:
    screen: Screen
    current: Current | None = None
    answers: tuple[Entry[EvalAnswerPayload], ...] = ()


def offered(questions: Sequence[EvalQuestionPayload]) -> list[EvalQuestionPayload]:
    return [q for q in questions if q.type != QuestionType.CHANGED_CONSTRAINT]


def place(
    record: Record, session: GroupSession, break_after: str, choice: Choice | None
) -> Place:
    version = session.question_set_version(record.student.github_id)
    question_set = None if version is None else record.question_set(version)
    if version is None or question_set is None:
        return Place(Screen.NO_QUESTION_SET)
    answers = tuple(
        a
        for a in record.all(EvalAnswerPayload)
        if a.payload.question_set_version == version
    )
    first = {a.payload.question: a.payload for a in answers if not a.payload.follow_up}
    followed = {a.payload.question for a in answers if a.payload.follow_up}
    questions = offered(question_set.payload.questions)
    for number, question in enumerate(questions, start=1):
        current = Current(question, number, len(questions), version)
        sent = first.get(question.number)
        if sent is None:
            reached = {q.competency for q in questions if q.number in first}
            if _waits_for_the_break(
                current, reached, answers, session.pauses, break_after
            ):
                return Place(Screen.BREAK_NEXT, current, answers)
            return Place(Screen.QUESTION, current, answers)
        follow_up = _follow_up(question, sent, record)
        if follow_up is not None and question.number not in followed:
            return Place(
                Screen.QUESTION, replace(current, follow_up=follow_up), answers
            )
    changed = next(
        (
            q
            for q in question_set.payload.questions
            if q.type == QuestionType.CHANGED_CONSTRAINT
        ),
        None,
    )
    if changed is None or changed.number in first or choice == Choice.FINISH:
        return Place(Screen.END, None, answers)
    if choice == Choice.CHANGED_CONSTRAINT:
        current = Current(changed, len(questions) + 1, len(questions), version)
        return Place(Screen.QUESTION, current, answers)
    return Place(Screen.CHANGED_CONSTRAINT_OR_FINISH, None, answers)


def _follow_up(
    question: EvalQuestionPayload, sent: EvalAnswerPayload, record: Record
) -> FollowUp | None:
    if question.type != QuestionType.SHOW or sent.dont_know:
        return None
    link = sent.link or _self_assessment_link(record, question)
    if link is None:
        return None
    written = question.follow_up if link == question.follow_up_link else None
    wording = written or question.follow_up_fallback
    return None if wording is None else FollowUp(wording, link)


def _self_assessment_link(record: Record, question: EvalQuestionPayload) -> str | None:
    assessment = record.latest(SelfAssessmentPayload, question.competency)
    if assessment is None or question.point is None:
        return None
    rated = assessment.payload.levels.get(question.point)
    return None if rated is None else rated.link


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
