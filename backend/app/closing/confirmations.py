from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum

from app.closing import Refused

_ALREADY_RUNNING = (
    "A confirmation of this Evidence Plan is already running: "
    "this page shows the plan once it is stored."
)


class ConfirmationState(Enum):
    NONE = "none"
    RUNNING = "running"
    FAILED = "failed"


@dataclass(frozen=True)
class Confirmation:
    state: ConfirmationState
    message: str | None = None


_NO_CONFIRMATION = Confirmation(ConfirmationState.NONE)


class Confirmations:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_student: dict[tuple[int, str], Confirmation] = {}

    def of(self, student: int, competency: str) -> Confirmation:
        with self._lock:
            return self._by_student.get((student, competency), _NO_CONFIRMATION)

    @contextmanager
    def running(
        self,
        student: int,
        competency: str,
        failure_message: Callable[[Exception], str],
    ) -> Iterator[None]:
        key = (student, competency)
        with self._lock:
            if self._by_student.get(key, _NO_CONFIRMATION).state is (
                ConfirmationState.RUNNING
            ):
                raise Refused(409, _ALREADY_RUNNING)
            self._by_student[key] = Confirmation(ConfirmationState.RUNNING)
        ended = _NO_CONFIRMATION
        try:
            yield
        except Exception as error:
            ended = Confirmation(ConfirmationState.FAILED, failure_message(error))
            raise
        finally:
            self._end(key, ended)

    def _end(self, key: tuple[int, str], confirmation: Confirmation) -> None:
        with self._lock:
            if confirmation == _NO_CONFIRMATION:
                self._by_student.pop(key, None)
            else:
                self._by_student[key] = confirmation
