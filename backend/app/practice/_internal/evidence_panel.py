from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from app import evidence_panel
from app.auth import current_student
from app.evidence_panel import Declaration, EvidencePanel
from app.links import LinkRefused
from app.roster import Student
from app.settings import Settings
from app.store import StoredDeclaration

from .evidence import (
    _competency,
    _declaration_payload,
    _declared,
)
from .models import (
    DeclarationIn,
    ProjectIn,
)
from .review import _course_points
from .steps import (
    _after_the_reading_day,
    _calendar,
    _group,
    _page,
    _refuse_after_the_reading_day,
    _scale,
    _store,
)
from .steps import (
    _competency as _course_competency,
)

router = APIRouter()


@router.get("/api/competencies/{competency}/evidence-panel", tags=["practice"])
def evidence_panel_view(
    competency: str, request: Request, student: Student = Depends(current_student)
) -> EvidencePanel:
    return _read_panel(
        request, student, competency, evidence_panel.PanelReading.STORED_OR_LIVE
    )


@router.post("/api/competencies/{competency}/evidence-panel/refresh", tags=["practice"])
def refresh_evidence_panel(
    competency: str, request: Request, student: Student = Depends(current_student)
) -> EvidencePanel:
    return _read_panel(
        request, student, competency, evidence_panel.PanelReading.REFRESH
    )


def _read_panel(
    request: Request,
    student: Student,
    competency: str,
    reading: evidence_panel.PanelReading,
) -> EvidencePanel:
    c = _competency(request, competency, student)
    record = _store(request).record(student)
    declared = record.declaration(c)
    if _after_the_reading_day(request):
        reading = evidence_panel.PanelReading.STORED
    return evidence_panel.read_panel(
        c,
        _course_points(
            _page(request, c, student),
            record,
            _scale(request),
            _course_competency(request, c),
        ),
        request.app.state.repository_reading,
        student,
        _group(request, student),
        None if declared is None else _declared(declared, request, student),
        reading,
        links_checked_against=_calendar(request).reading_day_at,
    )


EVIDENCE_PROJECT = "/api/competencies/{competency}/evidence-project"


@router.post(f"{EVIDENCE_PROJECT}/check", tags=["practice"])
def check_project_access(
    competency: str,
    sent: ProjectIn,
    request: Request,
    student: Student = Depends(current_student),
) -> evidence_panel.Access:
    _competency(request, competency, student)
    try:
        project = evidence_panel.parse_project(sent.url)
    except LinkRefused as error:
        raise HTTPException(422, str(error)) from error
    settings: Settings = request.app.state.settings
    return evidence_panel.access(
        project,
        student.evidence_project,
        request.app.state.access_check,
        settings.github_app_slug,
    )


@router.post(f"{EVIDENCE_PROJECT}/declaration", tags=["practice"])
def declare_evidence_project(
    competency: str,
    sent: DeclarationIn,
    request: Request,
    student: Student = Depends(current_student),
) -> Declaration:
    c = _competency(request, competency, student)
    declaration = _declaration_payload(request, student, sent)
    _refuse_after_the_reading_day(request, "your Evidence Project")
    entry = _store(request).send_declaration(student, c, declaration)
    return _declared(
        StoredDeclaration.from_payload(entry.payload, entry.at, c), request, student
    )


@router.delete(f"{EVIDENCE_PROJECT}/declaration", tags=["practice"])
def withdraw_evidence_project(
    competency: str, request: Request, student: Student = Depends(current_student)
) -> None:
    c = _competency(request, competency, student)
    _refuse_after_the_reading_day(request, "your Evidence Project")
    store = _store(request)
    declared = store.record(student).declaration(c)
    if declared is None:
        raise HTTPException(409, f"No other Evidence Project is declared for {c}")
    if declared.for_every_competency:
        raise HTTPException(
            409,
            f"Your Evidence Project is declared for every Competency: "
            f"declare another for {c} instead",
        )
    store.withdraw_declaration(student, c)
