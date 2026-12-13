from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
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


@dataclass(frozen=True)
class Pause:
    started: datetime
    ended: datetime | None = None


@dataclass(frozen=True)
class Held:
    state: SessionState = SessionState.NOT_OPEN
    pauses: tuple[Pause, ...] = ()
    back_at: str | None = None
    question_sets: Mapping[int, int | None] = field(default_factory=dict)

    def question_set_version(self, github_id: int) -> int | None:
        return self.question_sets.get(github_id)


class GroupSessions:
    def __init__(self) -> None:
        self._held: dict[str, Held] = {}
        self._lock = Lock()

    def held(self, group: str) -> Held:
        with self._lock:
            return self._held.get(group, Held())

    def state(self, group: str) -> SessionState:
        return self.held(group).state

    def change(
        self,
        group: str,
        change: Change,
        at: datetime,
        back_at: str | None = None,
        question_sets: Mapping[int, int | None] | None = None,
    ) -> SessionState:
        with self._lock:
            now = self._held.get(group, Held())
            after = _ALLOWED[change].get(now.state)
            if after is None:
                raise ChangeRefused(group, now.state, change)
            self._held[group] = _changed(now, change, after, at, back_at, question_sets)
            return after


def _changed(
    held: Held,
    change: Change,
    after: SessionState,
    at: datetime,
    back_at: str | None,
    question_sets: Mapping[int, int | None] | None,
) -> Held:
    if change == Change.OPEN:
        return Held(after, question_sets=dict(question_sets or {}))
    if change == Change.PAUSE:
        return Held(after, (*held.pauses, Pause(at)), back_at, held.question_sets)
    if held.pauses and held.pauses[-1].ended is None:
        ended = Pause(held.pauses[-1].started, at)
        return Held(after, (*held.pauses[:-1], ended), None, held.question_sets)
    return Held(after, held.pauses, None, held.question_sets)
