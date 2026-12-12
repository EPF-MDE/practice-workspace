from __future__ import annotations

import base64
import binascii
import json

from fastapi import APIRouter, Depends, HTTPException, Request

from app.auth import current_student
from app.content import (
    Answer,
    Page,
    Step,
)
from app.roster import Student
from app.settings import Settings
from app.store import AnswerPayload, DrawingPayload

from .events import _log_event
from .models import (
    MAX_PNG_BYTES,
    MAX_SNAPSHOT_BYTES,
    PNG_SIGNATURE,
    AnswerIn,
    AnswerSent,
    CheckPointsIn,
    CheckPointsSent,
    CompetencyPage,
    ConfirmationOut,
    DrawingIn,
    DrawingStored,
    MyDrawing,
    Question,
    QuestionIn,
)
from .review import (
    _draft,
    _evidence_plan,
    _evidence_project,
    _levels_now,
    _self_assessment,
)
from .steps import (
    _after_the_close,
    _after_the_reading_day,
    _calendar,
    _competency,
    _confirmations,
    _drawing_sent,
    _hints,
    _page,
    _reference,
    _refuse_after_the_close,
    _scale,
    _step,
    _step_out,
    _store,
    _waits_for,
)

router = APIRouter()


@router.get("/api/competencies/{competency}", tags=["practice"])
def competency_page(
    competency: str, request: Request, student: Student = Depends(current_student)
) -> CompetencyPage:
    course_competency = _competency(request, competency)
    page = course_competency.content.for_group(student.group)
    confirmation = _confirmations(request).of(student.github_id, page.competency)
    record = _store(request).record(student)
    settings: Settings = request.app.state.settings
    calendar = _calendar(request)
    hints = _hints(page, record)
    return CompetencyPage(
        competency=page.competency,
        title=course_competency.title,
        intro_html=page.intro_html,
        steps=[_step_out(step, page, record, hints) for step in page.steps],
        closes_at=calendar.closes_at,
        closed=_after_the_close(request),
        reading_day_at=calendar.reading_day_at,
        reading_day_passed=_after_the_reading_day(request),
        self_assessment=_self_assessment(record, page.competency),
        evidence_plan=_evidence_plan(record, page.competency),
        confirmation=ConfirmationOut(
            state=confirmation.state, message=confirmation.message
        ),
        evidence_plan_draft=_draft(
            page,
            record,
            _levels_now(record, page.competency),
            _scale(request),
        ),
        evidence_project=_evidence_project(record, page.competency),
        tldraw_license_key=settings.tldraw_license_key,
    )


def _refuse_an_incomplete_competency_check(step: Step, answer: AnswerIn) -> None:
    unanswered = [f.id for f in step.fields if not answer.fields.get(f.id, "").strip()]
    if unanswered:
        raise HTTPException(
            422,
            "Answer every field of a Competency Check before sending it: "
            f"{', '.join(unanswered)}",
        )


@router.post("/api/competencies/{competency}/steps/{step_id}/answer", tags=["practice"])
def send_answer(
    competency: str,
    step_id: str,
    answer: AnswerIn,
    request: Request,
    student: Student = Depends(current_student),
) -> AnswerSent:
    page = _page(request, competency, student)
    step = _step(page, step_id)
    field_ids = {f.id for f in step.fields}
    if not field_ids:
        raise HTTPException(422, "This step takes no answer")
    unknown = set(answer.fields) - field_ids
    if unknown:
        raise HTTPException(
            422, f"Not a field of this step: {', '.join(sorted(unknown))}"
        )
    if not any(text.strip() for text in answer.fields.values()):
        raise HTTPException(422, "Write something in at least one field before sending")
    not_an_option = sorted(
        f.id
        for f in step.fields
        if f.options and answer.fields.get(f.id, "") not in ("", *f.options)
    )
    if not_an_option:
        raise HTTPException(
            422, f"Pick one of the options offered: {', '.join(not_an_option)}"
        )
    if step.has_correct_option:
        _refuse_an_incomplete_competency_check(step, answer)
    _refuse_after_the_close(request, "answers")
    record = _store(request).record(student)
    waits_for = _waits_for(step, page, record)
    if waits_for:
        raise HTTPException(
            409,
            f"Send your answer to “{waits_for.title}” first: this step starts from it.",
        )
    if step.has_correct_option and record.latest(AnswerPayload, competency, step_id):
        raise HTTPException(
            409,
            "You sent this Competency Check already: it keeps your first answer.",
        )
    entry = _store(request).send_answer(student, competency, step_id, answer.fields)
    _log_event(
        "answer_sent",
        student,
        competency=competency,
        step=step_id,
        version=entry.version,
    )
    return AnswerSent(
        version=entry.version,
        sent_at=entry.at,
        unlocked=[b.html for b in step.blocks if isinstance(b, Answer)],
    )


@router.post(
    "/api/competencies/{competency}/steps/{step_id}/questions", tags=["practice"]
)
def ask_question(
    competency: str,
    step_id: str,
    question: QuestionIn,
    request: Request,
    student: Student = Depends(current_student),
) -> Question:
    _step(_page(request, competency, student), step_id)
    if not question.text.strip():
        raise HTTPException(422, "Write your question before sending it")
    _refuse_after_the_close(request, "questions")
    entry = _store(request).send_question(
        student, competency, step_id, question.text.strip()
    )
    return Question(text=entry.payload.text, asked_at=entry.at)


def _drawing_step(page: Page, step_id: str) -> Step:
    step = _step(page, step_id)
    if step.kind != "drawing":
        raise HTTPException(422, "This step takes no drawing")
    return step


def _png(png_base64: str) -> bytes:
    if len(png_base64) > MAX_PNG_BYTES * 4 // 3 + 4:
        raise HTTPException(
            413,
            "This drawing is too large to send: remove an image pasted into it, then "
            "try again",
        )
    try:
        png = base64.b64decode(png_base64, validate=True)
    except (binascii.Error, ValueError) as error:
        raise HTTPException(422, "The drawing's image could not be read") from error
    if not png.startswith(PNG_SIGNATURE):
        raise HTTPException(422, "The drawing's image is not a PNG")
    return png


@router.post(
    "/api/competencies/{competency}/steps/{step_id}/drawing", tags=["practice"]
)
def send_drawing(
    competency: str,
    step_id: str,
    drawing: DrawingIn,
    request: Request,
    student: Student = Depends(current_student),
) -> DrawingStored:
    step = _drawing_step(_page(request, competency, student), step_id)
    png = _png(drawing.png_base64)
    if not isinstance(drawing.snapshot.get("document"), dict):
        raise HTTPException(422, "The drawing's snapshot is not a tldraw snapshot")
    if len(json.dumps(drawing.snapshot, ensure_ascii=False)) > MAX_SNAPSHOT_BYTES:
        raise HTTPException(
            413,
            "This drawing is too large to send: remove an image pasted into it, then "
            "try again",
        )
    _refuse_after_the_close(request, "drawings")
    entry = _store(request).send_drawing(
        student, competency, step_id, png, drawing.snapshot
    )
    reference = step.reference
    return DrawingStored(
        **_drawing_sent(entry).model_dump(),
        reference=_reference(reference, True) if reference else None,
        unlocked=[b.html for b in step.blocks if isinstance(b, Answer)],
    )


@router.get("/api/competencies/{competency}/steps/{step_id}/drawing", tags=["practice"])
def my_drawing(
    competency: str,
    step_id: str,
    request: Request,
    student: Student = Depends(current_student),
) -> MyDrawing:
    _drawing_step(_page(request, competency, student), step_id)
    store = _store(request)
    entry = store.record(student).latest(DrawingPayload, competency, step_id)
    files = store.drawing(student, competency, step_id) if entry else None
    if entry is None or files is None:
        raise HTTPException(404, "No drawing sent for this step yet")
    return MyDrawing(version=entry.version, sent_at=entry.at, snapshot=files.snapshot)


@router.post(
    "/api/competencies/{competency}/steps/{step_id}/check-points", tags=["practice"]
)
def tick_missed_check_points(
    competency: str,
    step_id: str,
    ticks: CheckPointsIn,
    request: Request,
    student: Student = Depends(current_student),
) -> CheckPointsSent:
    step = _drawing_step(_page(request, competency, student), step_id)
    reference = step.reference
    known = [c.id for c in reference.check_points] if reference else []
    unknown = set(ticks.missed) - set(known)
    if unknown:
        raise HTTPException(
            422, f"Not a check point of this drawing: {', '.join(sorted(unknown))}"
        )
    _refuse_after_the_close(request, "check points")
    store = _store(request)
    if store.record(student).latest(DrawingPayload, competency, step_id) is None:
        raise HTTPException(
            409,
            "Send your drawing first: the check points come with the Reference Drawing",
        )
    missed = [c for c in known if c in ticks.missed]
    entry = store.send_missed_check_points(student, competency, step_id, missed)
    return CheckPointsSent(
        missed=entry.payload.missed, version=entry.version, sent_at=entry.at
    )
