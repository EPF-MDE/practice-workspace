from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from app import closing, evidence_panel
from app.auth import current_student
from app.closing.confirmations import Confirmations
from app.content import Page
from app.roster import Student
from app.store import (
    EvidencePlanPayload,
    SelfAssessmentPayload,
    StoredDeclaration,
)

from .events import _log_event
from .evidence import (
    _changed,
    _declaration_payload,
    _declared,
)
from .models import (
    ClosingIn,
    ConfirmationOut,
    Draft,
    EvidencePlanIn,
    EvidencePlanVersion,
    LevelsIn,
    SelfAssessmentIn,
    Stored,
)
from .review import (
    _course_points,
    _draft,
    _drafted,
    _levels,
    _levels_now,
    _plan_version,
    _ticks,
)
from .steps import (
    _now,
    _page,
    _phase,
    _refuse_after_the_reading_day,
    _scale,
    _store,
    _upstream,
)

router = APIRouter()

CONFIRMATION_FAILED = (
    "Your Evidence Plan was not confirmed: nothing was stored. Confirm it again."
)


@router.post("/api/competencies/{competency}/self-assessment", tags=["practice"])
def send_self_assessment(
    competency: str,
    sent: SelfAssessmentIn,
    request: Request,
    student: Student = Depends(current_student),
) -> Stored:
    page = _page(request, competency, student)
    scale = _scale(request)
    levels = _levels(page, sent.levels, scale)
    phase = _phase(request)
    _refuse_after_the_reading_day(request, "your Self-assessment")
    store = _store(request)
    record = store.record(student)
    try:
        closing.check_move(_levels_now(record, competency), levels, phase, scale)
    except closing.Refused as refused:
        raise HTTPException(refused.status, refused.message) from refused
    ticks = _ticks(page, record, sent.missed_check_points or {}, phase)
    entry = store.send_self_assessment(
        student,
        competency,
        SelfAssessmentPayload(levels=levels, missed_check_points=ticks),
    )
    _log_event(
        "self_assessment_sent",
        student,
        competency=competency,
        version=entry.version,
        points=len(levels),
    )
    return Stored(version=entry.version, sent_at=entry.at)


@router.post("/api/competencies/{competency}/evidence-plan/draft", tags=["practice"])
def draft_evidence_plan(
    competency: str,
    sent: LevelsIn,
    request: Request,
    student: Student = Depends(current_student),
) -> Draft:
    page = _page(request, competency, student)
    scale = _scale(request)
    levels = _levels(page, sent.levels, scale) if sent.levels else {}
    _log_event(
        "evidence_plan_drafted", student, competency=competency, points=len(levels)
    )
    return Draft(text=_draft(page, _store(request).record(student), levels, scale))


@router.post("/api/competencies/{competency}/evidence-plan", tags=["practice"])
def send_evidence_plan(
    competency: str,
    sent: EvidencePlanIn,
    request: Request,
    student: Student = Depends(current_student),
) -> EvidencePlanVersion:
    page = _page(request, competency, student)
    _refuse_after_the_reading_day(request, "your Evidence Plan")
    store = _store(request)
    record = store.record(student)
    latest = record.latest(EvidencePlanPayload, competency)
    entry = store.send_evidence_plan(
        student,
        competency,
        EvidencePlanPayload(
            text=sent.text,
            drafted=_drafted(page, record, sent.text, sent.drafted, _scale(request)),
            example=latest.payload.example if latest else None,
            confirmed=latest.payload.confirmed if latest else False,
        ),
    )
    return _plan_version(entry)


@router.post("/api/competencies/{competency}/close", tags=["practice"])
def close_competency(
    competency: str,
    sent: ClosingIn,
    request: Request,
    student: Student = Depends(current_student),
) -> EvidencePlanVersion:
    page = _page(request, competency, student)
    confirmations: Confirmations = request.app.state.confirmations
    try:
        with confirmations.running(student.github_id, competency, _failure_message):
            return _confirm(competency, sent, request, student, page)
    except closing.Refused as refused:
        raise HTTPException(refused.status, refused.message) from refused


def _confirmation(
    request: Request, student: Student, competency: str
) -> ConfirmationOut | None:
    confirmations: Confirmations = request.app.state.confirmations
    found = confirmations.of(student.github_id, competency)
    if found is None:
        return None
    return ConfirmationOut(state=found.state, message=found.message)


def _failure_message(error: Exception) -> str:
    if isinstance(error, HTTPException) and isinstance(error.detail, str):
        return error.detail
    return CONFIRMATION_FAILED


def _confirm(
    competency: str,
    sent: ClosingIn,
    request: Request,
    student: Student,
    page: Page,
) -> EvidencePlanVersion:
    if not sent.example.strip():
        raise HTTPException(422, "Write one example you will show at the Eval")
    declaration = (
        _declaration_payload(request, student, sent.declaration)
        if sent.declaration
        else None
    )
    _refuse_after_the_reading_day(request, "your Evidence Plan")
    store = _store(request)
    record = store.record(student)
    if record.latest(SelfAssessmentPayload, competency) is None:
        raise HTTPException(
            409, "Send your Self-assessment first: the Evidence Plan is drafted from it"
        )
    current = record.declaration()
    changed = (
        declaration
        if declaration and (current is None or _changed(current, declaration))
        else None
    )
    if changed:
        current = StoredDeclaration.from_payload(changed, _now(request))
    panel = evidence_panel.read_panel(
        competency,
        _course_points(page, record, _scale(request)),
        request.app.state.repository_reading,
        student,
        _upstream(request, student),
        None if current is None else _declared(current, request, student),
        evidence_panel.PanelReading.STORED,
    )
    plan = EvidencePlanPayload(
        text=sent.text,
        example=sent.example.strip(),
        confirmed=True,
        drafted=_drafted(page, record, sent.text, sent.drafted, _scale(request)),
        declaration=changed,
        evidence_panel_snapshot=evidence_panel.snapshot(panel),
    )
    entry = store.send_evidence_plan(student, competency, plan)
    _log_event(
        "evidence_plan_confirmed", student, competency=competency, version=entry.version
    )
    return _plan_version(entry)
