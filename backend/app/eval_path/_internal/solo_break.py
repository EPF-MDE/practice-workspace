from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from app.group_session import solo_sessions_of, student_in_open_session
from app.roster import Student

from .path import Screen
from .routes import NOT_THIS_SCREEN, now_of, paths_of, place_of

router = APIRouter()


@router.post("/api/eval/solo-session/break", tags=["eval"])
def take_solo_break(
    request: Request, student: Student = Depends(student_in_open_session)
) -> None:
    with paths_of(request).sending(student):
        found, _ = place_of(request, student)
        if found.screen != Screen.BREAK_OFFERED:
            raise HTTPException(409, NOT_THIS_SCREEN)
        solo_sessions_of(request).take_break(student, now_of(request))
