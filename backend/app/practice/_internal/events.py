from __future__ import annotations

import logging

from app.roster import Student

_events = logging.getLogger("app.practice")


def _log_event(event: str, student: Student, **attributes: object) -> None:
    _events.info(
        "%s %s",
        event,
        attributes,
        extra={"event": event, "login": student.github_login, **attributes},
    )
