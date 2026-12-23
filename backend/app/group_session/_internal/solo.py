from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from threading import Lock
from zoneinfo import ZoneInfo

from app.roster import Student
from app.store import (
    EVERY_COMPETENCY,
    EvalAnswerPayload,
    Record,
    SoloSessionPayload,
    Store,
)

from .states import GroupSession, Pause, SessionState


class SoloStanding(StrEnum):
    NOT_ALLOWED = "not-allowed"
    ALLOWED = "allowed"
    STARTED = "started"


class SoloRefused(Exception):
    def __init__(self, status: int, said: str) -> None:
        super().__init__(said)
        self.status = status


NOT_ALLOWED = "The Instructor has not let you start your own Eval."
NOT_THE_DAY = "You can start your Eval on {day} only, at the time you want."
NO_QUESTION_SET = "Your questions are not ready: tell the Instructor, then start again."
NOT_STARTED = "Your Eval has not started: start it first."
NO_BREAK_NOW = "The break is taken between two Competencies, before a question."
BREAK_TAKEN = "You have already taken your break: it is taken once."
NOT_ON_BREAK = "You are not on your break."


@dataclass(frozen=True)
class EvalDay:
    date: date
    zone: ZoneInfo

    @property
    def ends_at(self) -> datetime:
        return datetime.combine(self.date + timedelta(days=1), time(), self.zone)

    def has_begun(self, now: datetime) -> bool:
        return now.astimezone(self.zone).date() >= self.date

    def is_over(self, now: datetime) -> bool:
        return now.astimezone(self.zone) >= self.ends_at

    def is_today(self, now: datetime) -> bool:
        return self.has_begun(now) and not self.is_over(now)

    def in_words(self) -> str:
        return self.date.strftime("%-d %B %Y")


def solo_of(record: Record) -> SoloSessionPayload | None:
    latest = record.latest(SoloSessionPayload, EVERY_COMPETENCY)
    return None if latest is None else latest.payload


def standing(solo: SoloSessionPayload | None) -> SoloStanding:
    if solo is None:
        return SoloStanding.NOT_ALLOWED
    if solo.started_at is None:
        return SoloStanding.ALLOWED
    return SoloStanding.STARTED


def solo_state(solo: SoloSessionPayload, day: EvalDay, now: datetime) -> SessionState:
    if solo.started_at is None:
        return SessionState.NOT_OPEN
    if day.is_over(now):
        return SessionState.CLOSED
    if solo.break_started_at is not None and solo.break_ended_at is None:
        return SessionState.PAUSED
    return SessionState.OPEN


def as_session(
    record: Record, solo: SoloSessionPayload, state: SessionState
) -> GroupSession:
    pauses = (
        ()
        if solo.break_started_at is None
        else (Pause(solo.break_started_at, solo.break_ended_at),)
    )
    return GroupSession(
        state,
        pauses,
        question_sets={record.student.github_id: solo.question_set_version},
        opened_at=solo.started_at,
        solo=True,
    )


def question_set_held_to(record: Record) -> int | None:
    answers = record.all(EvalAnswerPayload)
    if answers:
        return answers[-1].payload.question_set_version
    newest = record.question_set()
    return None if newest is None else newest.version


class SoloSessions:
    def __init__(self, store: Store) -> None:
        self._store = store
        self._lock = Lock()
        self._closed: set[int] = set()

    def allow(self, student: Student, now: datetime) -> SoloSessionPayload:
        with self._lock:
            solo = solo_of(self._store.record(student))
            if solo is not None:
                return solo
            return self._send(student, SoloSessionPayload(allowed_at=now))

    def start(self, student: Student, day: EvalDay, now: datetime) -> None:
        with self._lock:
            [record] = self._store.read_again([student])
            solo = solo_of(record)
            if solo is None:
                raise SoloRefused(403, NOT_ALLOWED)
            if solo.started_at is not None:
                return
            if not day.is_today(now):
                raise SoloRefused(409, NOT_THE_DAY.format(day=day.in_words()))
            version = question_set_held_to(record)
            if version is None or record.question_set(version) is None:
                raise SoloRefused(409, NO_QUESTION_SET)
            self._send(
                student,
                solo.model_copy(
                    update={"started_at": now, "question_set_version": version}
                ),
            )

    def take_break(self, student: Student, now: datetime) -> None:
        with self._lock:
            solo = self._started(student)
            if solo.break_started_at is not None:
                raise SoloRefused(409, BREAK_TAKEN)
            self._send(student, solo.model_copy(update={"break_started_at": now}))

    def end_break(self, student: Student, now: datetime) -> None:
        with self._lock:
            solo = self._started(student)
            if solo.break_started_at is None or solo.break_ended_at is not None:
                raise SoloRefused(409, NOT_ON_BREAK)
            self._send(student, solo.model_copy(update={"break_ended_at": now}))

    def closes_now(self, student: Student) -> bool:
        with self._lock:
            if student.github_id in self._closed:
                return False
            self._closed.add(student.github_id)
            return True

    def _started(self, student: Student) -> SoloSessionPayload:
        solo = solo_of(self._store.record(student))
        if solo is None or solo.started_at is None:
            raise SoloRefused(409, NOT_STARTED)
        return solo

    def _send(self, student: Student, solo: SoloSessionPayload) -> SoloSessionPayload:
        return self._store.send_solo_session(student, solo).payload
