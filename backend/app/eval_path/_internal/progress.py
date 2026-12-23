from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.group_session import GroupSession
from app.store import Record

from .memory import EvalPaths
from .path import Current, Screen, place, seconds_spent, with_the_break_offered


@dataclass(frozen=True)
class Progress:
    version: int | None
    screen: Screen
    started: bool
    current: Current | None = None
    seconds_spent: int = 0
    current_defocus_seconds: int = 0


def progress(
    record: Record,
    session: GroupSession,
    break_after: str,
    paths: EvalPaths,
    now: datetime,
) -> Progress:
    version = session.question_set_version(record.student.github_id)
    found = place(
        record,
        session,
        break_after,
        paths.passed(record.student),
    )
    if found.current is not None:
        found = with_the_break_offered(
            found, session, paths.shown(record.student, found.current)
        )
    current = found.current
    if found.screen == Screen.NO_QUESTION_SET:
        return Progress(version, found.screen, started=False)
    if current is None:
        return Progress(version, found.screen, started=bool(found.answers))
    shown_at = paths.shown(record.student, current)
    return Progress(
        version,
        found.screen,
        started=bool(found.answers) or shown_at is not None,
        current=current,
        seconds_spent=seconds_spent(
            current.question.competency,
            found.answers,
            shown_at or now,
            now,
            session.pauses,
        ),
        current_defocus_seconds=sum(
            d.seconds for d in paths.defocus(record.student, current)
        ),
    )
