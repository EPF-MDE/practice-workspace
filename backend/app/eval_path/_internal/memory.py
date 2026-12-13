from __future__ import annotations

from datetime import datetime
from threading import Lock

from app.roster import Student

from .path import Choice, Current


class EvalPaths:
    def __init__(self) -> None:
        self._shown_at: dict[tuple[int, int, int, bool], datetime] = {}
        self._choices: dict[tuple[int, int], Choice] = {}
        self._sending: dict[int, Lock] = {}
        self._lock = Lock()

    def shown_at(self, student: Student, current: Current, now: datetime) -> datetime:
        key = (
            student.github_id,
            current.version,
            current.question.number,
            current.follow_up is not None,
        )
        with self._lock:
            return self._shown_at.setdefault(key, now)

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
