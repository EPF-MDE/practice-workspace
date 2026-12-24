from fastapi import APIRouter

from ._internal import routes, solo_routes
from ._internal.routes import student_in_open_session
from ._internal.sessions import (
    eval_with_group,
    may_start_alone,
    session_of,
    solo_sessions_of,
)
from ._internal.solo import SoloSessions
from ._internal.states import GroupSession, GroupSessions, Pause, SessionState

router = APIRouter()
router.include_router(routes.router)
router.include_router(solo_routes.router)

__all__ = [
    "GroupSession",
    "GroupSessions",
    "Pause",
    "SessionState",
    "SoloSessions",
    "eval_with_group",
    "may_start_alone",
    "router",
    "session_of",
    "solo_sessions_of",
    "student_in_open_session",
]
