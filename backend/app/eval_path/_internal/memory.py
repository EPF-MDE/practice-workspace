from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from threading import Lock

from app.roster import Student
from app.store import DefocusPayload

from .path import Asked, Choice, Current, Screen

type _QuestionKey = tuple[int, int, int, Asked]

ANOTHER_PAGE_TAKES_OVER_AFTER = timedelta(seconds=45)


class OpenInAnotherPage(Exception):
    pass


@dataclass(frozen=True)
class _Heartbeat:
    page: str
    at: datetime


@dataclass(frozen=True)
class Draft:
    text: str
    link: str


@dataclass(frozen=True)
class AtTheDesk:
    started: datetime
    ended: datetime | None = None


def _question_key(student: Student, current: Current) -> _QuestionKey:
    return (
        student.github_id,
        current.version,
        current.question.number,
        current.asked,
    )


def _still_there(spans: tuple[AtTheDesk, ...]) -> bool:
    return bool(spans) and spans[-1].ended is None


class EvalPaths:
    def __init__(self) -> None:
        self._shown_at: dict[_QuestionKey, datetime] = {}
        self._choices: dict[tuple[int, int], Choice] = {}
        self._passed: dict[int, frozenset[Screen]] = {}
        self._sending: dict[int, Lock] = {}
        self._heartbeat: dict[int, _Heartbeat] = {}
        self._desk: dict[int, tuple[AtTheDesk, ...]] = {}
        self._defocus: dict[_QuestionKey, tuple[DefocusPayload, ...]] = {}
        self._drafts: dict[_QuestionKey, Draft] = {}
        self._lock = Lock()

    def shown_at(self, student: Student, current: Current, now: datetime) -> datetime:
        with self._lock:
            return self._shown_at.setdefault(_question_key(student, current), now)

    def choice(self, student: Student, version: int | None) -> Choice | None:
        if version is None:
            return None
        with self._lock:
            return self._choices.get((student.github_id, version))

    def choose(self, student: Student, version: int, choice: Choice) -> None:
        with self._lock:
            self._choices[(student.github_id, version)] = choice

    def passed(self, student: Student) -> frozenset[Screen]:
        with self._lock:
            return self._passed.get(student.github_id, frozenset())

    def pass_screen(self, student: Student, screen: Screen) -> None:
        with self._lock:
            held = self._passed.get(student.github_id, frozenset())
            self._passed[student.github_id] = held | {screen}

    def shown(self, student: Student, current: Current) -> datetime | None:
        key = (
            student.github_id,
            current.version,
            current.question.number,
            current.asked,
        )
        with self._lock:
            return self._shown_at.get(key)

    def sending(self, student: Student) -> Lock:
        with self._lock:
            return self._sending.setdefault(student.github_id, Lock())

    def heartbeat(self, student: Student, page: str, now: datetime) -> datetime | None:
        with self._lock:
            last = self._heartbeat.get(student.github_id)
            if (
                last is not None
                and last.page != page
                and now - last.at <= ANOTHER_PAGE_TAKES_OVER_AFTER
            ):
                raise OpenInAnotherPage
            self._heartbeat[student.github_id] = _Heartbeat(page, now)
            return None if last is None else last.at

    def desk_spans(self, student: Student) -> tuple[AtTheDesk, ...]:
        with self._lock:
            return self._desk.get(student.github_id, ())

    def at_the_desk(self, student: Student) -> bool:
        return _still_there(self.desk_spans(student))

    def mark_at_the_desk(self, student: Student, at: bool, now: datetime) -> None:
        with self._lock:
            spans = self._desk.get(student.github_id, ())
            there = _still_there(spans)
            if at and not there:
                self._desk[student.github_id] = (*spans, AtTheDesk(now))
            if there and not at:
                self._desk[student.github_id] = (
                    *spans[:-1],
                    replace(spans[-1], ended=now),
                )

    def defocus(self, student: Student, current: Current) -> tuple[DefocusPayload, ...]:
        with self._lock:
            return self._defocus.get(_question_key(student, current), ())

    def add_defocus(
        self, student: Student, current: Current, defocus: DefocusPayload
    ) -> None:
        with self._lock:
            key = _question_key(student, current)
            self._defocus[key] = (*self._defocus.get(key, ()), defocus)

    def explain(
        self, student: Student, current: Current, index: int, reason: str
    ) -> None:
        with self._lock:
            key = _question_key(student, current)
            held = list(self._defocus.get(key, ()))
            held[index] = held[index].model_copy(update={"reason": reason})
            self._defocus[key] = tuple(held)

    def draft(self, student: Student, current: Current) -> Draft | None:
        with self._lock:
            return self._drafts.get(_question_key(student, current))

    def keep_draft(self, student: Student, current: Current, draft: Draft) -> None:
        with self._lock:
            self._drafts[_question_key(student, current)] = draft

    def drop_draft(self, student: Student, current: Current) -> None:
        with self._lock:
            self._drafts.pop(_question_key(student, current), None)
