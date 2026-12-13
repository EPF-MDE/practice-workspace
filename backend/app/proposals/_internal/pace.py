from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

MINUTE = timedelta(minutes=1)
HOUR = timedelta(hours=1)
PROPOSALS_UP_TO_PER_MINUTE = 60
PROPOSALS_UP_TO_PER_HOUR = 400
BETWEEN_TWO_PROPOSALS = HOUR / PROPOSALS_UP_TO_PER_HOUR


class ProposalPace:
    def __init__(self, writes_since: Callable[[datetime], int]):
        self._writes_since = writes_since
        self._last: datetime | None = None

    def allows(self, now: datetime) -> bool:
        if self._last is not None and now - self._last < BETWEEN_TWO_PROPOSALS:
            return False
        return (
            self._writes_since(now - MINUTE) < PROPOSALS_UP_TO_PER_MINUTE
            and self._writes_since(now - HOUR) < PROPOSALS_UP_TO_PER_HOUR
        )

    def written(self, now: datetime) -> None:
        self._last = now
