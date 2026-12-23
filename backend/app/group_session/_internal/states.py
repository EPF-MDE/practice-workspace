from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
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
class GroupSession:
    state: SessionState = SessionState.NOT_OPEN
    pauses: tuple[Pause, ...] = ()
    back_at: str | None = None
    question_sets: Mapping[int, int | None] = field(default_factory=dict)
    opened_at: datetime | None = None
    solo: bool = False

    def question_set_version(self, github_id: int) -> int | None:
        return self.question_sets.get(github_id)

    def ends_at(self, length: timedelta, now: datetime) -> datetime | None:
        if self.opened_at is None:
            return None
        paused = sum(((p.ended or now) - p.started for p in self.pauses), timedelta())
        return self.opened_at + length + paused


class GroupSessions:
    def __init__(self) -> None:
        self._sessions: dict[str, GroupSession] = {}
        self._lock = Lock()

    def session(self, group: str) -> GroupSession:
        with self._lock:
            return self._sessions.get(group, GroupSession())

    def change(
        self,
        group: str,
        change: Change,
        at: datetime,
        back_at: str | None = None,
        question_sets: Mapping[int, int | None] | None = None,
    ) -> SessionState:
        with self._lock:
            now = self._sessions.get(group, GroupSession())
            after = _ALLOWED[change].get(now.state)
            if after is None:
                raise ChangeRefused(group, now.state, change)
            self._sessions[group] = _changed(
                now, change, after, at, back_at, question_sets
            )
            return after


def _changed(
    session: GroupSession,
    change: Change,
    after: SessionState,
    at: datetime,
    back_at: str | None,
    question_sets: Mapping[int, int | None] | None,
) -> GroupSession:
    if change == Change.OPEN:
        return GroupSession(
            after, question_sets=dict(question_sets or {}), opened_at=at
        )
    if change == Change.PAUSE:
        return replace(
            session, state=after, pauses=(*session.pauses, Pause(at)), back_at=back_at
        )
    if session.pauses and session.pauses[-1].ended is None:
        ended = Pause(session.pauses[-1].started, at)
        return replace(
            session,
            state=after,
            pauses=(*session.pauses[:-1], ended),
            back_at=None,
        )
    return replace(session, state=after, back_at=None)
