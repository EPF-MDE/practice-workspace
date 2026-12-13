from __future__ import annotations

from datetime import datetime
from threading import Lock

from app.roster import Student

from .path import Current


class EvalPaths:
    def __init__(self) -> None:
        self._shown_at: dict[tuple[int, int, int], datetime] = {}
        self._sending: dict[int, Lock] = {}
        self._lock = Lock()

    def shown_at(self, student: Student, current: Current, now: datetime) -> datetime:
        key = (student.github_id, current.version, current.question.number)
        with self._lock:
            return self._shown_at.setdefault(key, now)

    def sending(self, student: Student) -> Lock:
        with self._lock:
            return self._sending.setdefault(student.github_id, Lock())
