from __future__ import annotations

from enum import StrEnum
from threading import Lock


class SessionState(StrEnum):
    NOT_OPEN = "not-open"
    OPEN = "open"
    PAUSED = "paused"
    CLOSED = "closed"


class Change(StrEnum):
    OPEN = "open"
    PAUSE = "pause"
    RESUME = "resume"
    CLOSE = "close"


_ALLOWED: dict[Change, dict[SessionState, SessionState]] = {
    Change.OPEN: {SessionState.NOT_OPEN: SessionState.OPEN},
    Change.PAUSE: {SessionState.OPEN: SessionState.PAUSED},
    Change.RESUME: {SessionState.PAUSED: SessionState.OPEN},
    Change.CLOSE: {
        SessionState.OPEN: SessionState.CLOSED,
        SessionState.PAUSED: SessionState.CLOSED,
    },
}


def changes_from(state: SessionState) -> list[Change]:
    return [change for change, allowed in _ALLOWED.items() if state in allowed]


_IN_WORDS = {
    SessionState.NOT_OPEN: "not open",
    SessionState.OPEN: "open",
    SessionState.PAUSED: "paused",
    SessionState.CLOSED: "closed",
}


class ChangeRefused(Exception):
    def __init__(self, group: str, state: SessionState, change: Change) -> None:
        super().__init__(
            f"The Group {group}'s session is {_IN_WORDS[state]}: "
            f"it cannot {change.value} now."
        )


class GroupSessions:
    def __init__(self) -> None:
        self._states: dict[str, SessionState] = {}
        self._lock = Lock()

    def state(self, group: str) -> SessionState:
        with self._lock:
            return self._states.get(group, SessionState.NOT_OPEN)

    def change(self, group: str, change: Change) -> SessionState:
        with self._lock:
            now = self._states.get(group, SessionState.NOT_OPEN)
            after = _ALLOWED[change].get(now)
            if after is None:
                raise ChangeRefused(group, now, change)
            self._states[group] = after
            return after
