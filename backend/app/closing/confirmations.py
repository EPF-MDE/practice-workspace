from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum

from app.closing import Refused

ALREADY_RUNNING = (
    "Your Evidence Plan is already being confirmed, from another tab or from this "
    "page before it reloaded: this page shows it once stored."
)


class ConfirmationState(StrEnum):
    RUNNING = "running"
    FAILED = "failed"


@dataclass(frozen=True)
class Confirmation:
    state: ConfirmationState
    message: str | None = None


class Confirmations:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_student: dict[tuple[int, str], Confirmation] = {}

    def of(self, github_id: int, competency: str) -> Confirmation | None:
        with self._lock:
            return self._by_student.get((github_id, competency))

    @contextmanager
    def running(
        self,
        github_id: int,
        competency: str,
        message_of: Callable[[Exception], str],
    ) -> Iterator[None]:
        key = (github_id, competency)
        with self._lock:
            current = self._by_student.get(key)
            if current is not None and current.state is ConfirmationState.RUNNING:
                raise Refused(409, ALREADY_RUNNING)
            self._by_student[key] = Confirmation(ConfirmationState.RUNNING)
        ended: Confirmation | None = None
        try:
            yield
        except Exception as error:
            ended = Confirmation(ConfirmationState.FAILED, message_of(error))
            raise
        finally:
            with self._lock:
                if ended is None:
                    del self._by_student[key]
                else:
                    self._by_student[key] = ended
