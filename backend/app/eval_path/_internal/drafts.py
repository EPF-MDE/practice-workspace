from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.group_session import student_in_open_session
from app.roster import Student

from .memory import Draft
from .routes import DraftOut, asked_now, paths_of


class DraftIn(BaseModel):
    number: int
    follow_up: bool = False
    text: str = ""
    link: str = ""


router = APIRouter()


@router.put("/api/eval/draft", tags=["eval"])
def save_draft(
    draft: DraftIn,
    request: Request,
    student: Student = Depends(student_in_open_session),
) -> DraftOut:
    paths = paths_of(request)
    with paths.sending(student):
        current = asked_now(request, student, draft.number, draft.follow_up)
        paths.keep_draft(student, current, Draft(draft.text, draft.link))
    return DraftOut(text=draft.text, link=draft.link)
