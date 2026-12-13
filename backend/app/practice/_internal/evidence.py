from __future__ import annotations

from fastapi import HTTPException, Request

from app import evidence_panel
from app.course import COMPETENCIES
from app.evidence_panel import AnotherLink, Declaration, Project
from app.links import LinkRefused
from app.roster import Student
from app.settings import Settings
from app.store import GITHUB, DeclarationPayload, StoredDeclaration

from .models import (
    DeclarationIn,
)


def _changed(current: StoredDeclaration, new: DeclarationPayload) -> bool:
    return (current.url, current.what_to_read) != (new.url, new.what_to_read)


def _project(student: Student, sent: DeclarationIn) -> Project | AnotherLink:
    if not sent.url.strip() and student.evidence_project:
        return Project(GITHUB, student.evidence_project)
    return evidence_panel.parse_project(sent.url)


def _declaration_payload(
    request: Request, student: Student, sent: DeclarationIn
) -> DeclarationPayload:
    try:
        project = _project(student, sent)
    except LinkRefused as error:
        raise HTTPException(422, str(error)) from error
    if not sent.what_to_read.strip():
        raise HTTPException(
            422,
            "Say in a note what to read in this project: a branch, a folder, a file",
        )
    settings: Settings = request.app.state.settings
    checked = evidence_panel.access(
        project,
        student.evidence_project,
        request.app.state.access_check,
        settings.github_app_slug,
    )
    return DeclarationPayload(
        url=project.url,
        what_to_read=sent.what_to_read.strip(),
        repository_path=project.repository,
        host=project.host,
        access_when_declared=checked.status,
    )


def _declared(
    declared: StoredDeclaration, request: Request, student: Student
) -> Declaration:
    project = (
        AnotherLink(declared.url)
        if declared.repository_path is None
        else Project(declared.host, declared.repository_path)
    )
    settings: Settings = request.app.state.settings
    return Declaration(
        url=project.url,
        what_to_read=declared.what_to_read,
        repository=project.repository,
        host=project.host,
        declares_roster_evidence_project=evidence_panel.is_roster_evidence_project(
            project.repository, student.evidence_project
        ),
        declared_at=declared.at,
        for_every_competency=declared.for_every_competency,
        access=evidence_panel.access(
            project,
            student.evidence_project,
            request.app.state.access_check,
            settings.github_app_slug,
        ),
    )


def _competency(request: Request, competency: str, student: Student) -> str:
    if competency not in COMPETENCIES:
        raise HTTPException(404, f"No Competency {competency}")
    return competency
