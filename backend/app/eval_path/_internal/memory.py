from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from threading import Lock

from app.roster import Student
from app.store import DefocusPayload

from .path import Asked, Choice, Current

type _Question = tuple[int, int, int, Asked]


@dataclass(frozen=True)
class AtTheDesk:
    started: datetime
    ended: datetime | None = None


def _question(student: Student, current: Current) -> _Question:
    return (
        student.github_id,
        current.version,
        current.question.number,
        current.asked,
    )


class EvalPaths:
    def __init__(self) -> None:
        self._shown_at: dict[_Question, datetime] = {}
        self._choices: dict[tuple[int, int], Choice] = {}
        self._sending: dict[int, Lock] = {}
        self._heartbeat: dict[int, datetime] = {}
        self._desk: dict[int, tuple[AtTheDesk, ...]] = {}
        self._defocus: dict[_Question, tuple[DefocusPayload, ...]] = {}
        self._lock = Lock()

    def shown_at(self, student: Student, current: Current, now: datetime) -> datetime:
        with self._lock:
            return self._shown_at.setdefault(_question(student, current), now)

    def choice(self, student: Student, version: int | None) -> Choice | None:
        if version is None:
            return None
        with self._lock:
            return self._choices.get((student.github_id, version))

    def choose(self, student: Student, version: int, choice: Choice) -> None:
        with self._lock:
            self._choices[(student.github_id, version)] = choice

    def sending(self, student: Student) -> Lock:
        with self._lock:
            return self._sending.setdefault(student.github_id, Lock())

    def heartbeat(self, student: Student, now: datetime) -> datetime | None:
        with self._lock:
            last = self._heartbeat.get(student.github_id)
            self._heartbeat[student.github_id] = now
            return last

    def desk(self, student: Student) -> tuple[AtTheDesk, ...]:
        with self._lock:
            return self._desk.get(student.github_id, ())

    def at_the_desk(self, student: Student) -> bool:
        spans = self.desk(student)
        return bool(spans) and spans[-1].ended is None

    def mark_at_the_desk(self, student: Student, at: bool, now: datetime) -> None:
        with self._lock:
            spans = self._desk.get(student.github_id, ())
            there = bool(spans) and spans[-1].ended is None
            if at and not there:
                self._desk[student.github_id] = (*spans, AtTheDesk(now))
            if there and not at:
                self._desk[student.github_id] = (
                    *spans[:-1],
                    replace(spans[-1], ended=now),
                )

    def defocus(self, student: Student, current: Current) -> tuple[DefocusPayload, ...]:
        with self._lock:
            return self._defocus.get(_question(student, current), ())

    def add_defocus(
        self, student: Student, current: Current, defocus: DefocusPayload
    ) -> None:
        with self._lock:
            key = _question(student, current)
            self._defocus[key] = (*self._defocus.get(key, ()), defocus)

    def explain(
        self, student: Student, current: Current, index: int, reason: str
    ) -> None:
        with self._lock:
            key = _question(student, current)
            held = list(self._defocus.get(key, ()))
            held[index] = held[index].model_copy(update={"reason": reason})
            self._defocus[key] = tuple(held)
