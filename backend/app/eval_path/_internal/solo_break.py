from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from app.group_session import SoloRefused, SoloSessions, student_in_open_session
from app.roster import Student

from .path import Screen
from .routes import NOT_THIS_SCREEN, now_of, paths_of, place_of

router = APIRouter()


@router.post("/api/eval/solo-session/break", tags=["eval"])
def take_solo_break(
    request: Request, student: Student = Depends(student_in_open_session)
) -> None:
    solo_sessions: SoloSessions = request.app.state.solo_sessions
    with paths_of(request).sending(student):
        found, _ = place_of(request, student)
        if found.screen != Screen.BREAK_OFFERED:
            raise HTTPException(409, NOT_THIS_SCREEN)
        try:
            solo_sessions.take_break(student, now_of(request))
        except SoloRefused as refused:
            raise HTTPException(refused.status, str(refused)) from refused
