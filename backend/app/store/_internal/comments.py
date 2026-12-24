from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import datetime
from typing import Any

from app.roster import Student
from app.store._internal.model import LINE_CHARS, Entry
from app.store._internal.payloads import (
    AnswerPayload,
    CanDoPayload,
    CheckPointsPayload,
    DeclarationPayload,
    DeskNotePayload,
    DrawingPayload,
    EvalAnswerPayload,
    EvidencePanelSnapshotPayload,
    EvidencePlanPayload,
    EvidenceRecordPayload,
    Kind,
    OnAnEvalAnswer,
    OnAnEvalQuestion,
    Payload,
    ProposalPayload,
    QuestionPayload,
    QuestionSetPayload,
    SelfAssessmentPayload,
    SoloSessionPayload,
    UnreadablePayload,
    WithdrawalPayload,
    read_payload,
)

FENCE = "json practice"
_BLOCK = re.compile(r"^```json practice\n(\{.*\})\n```$", re.MULTILINE)
_MARKER = "<!-- practice-student-id: {} -->"
MARKER_RE = re.compile(r"<!-- practice-student-id: (\d+) -->")
_STEP_OR_DRAWING_FIELD: dict[str, str] = {
    Kind.ANSWER: "step",
    Kind.QUESTION: "step",
    Kind.DRAWING: "drawing",
    Kind.CHECK_POINTS: "drawing",
}


def _line(
    competency: str | None,
    step_or_drawing: str | None,
    version: int,
    payload: Payload,
) -> str:
    v = f"(version {version})"
    match payload:
        case AnswerPayload():
            return f"**Answer** to {competency}, step `{step_or_drawing}` {v}"
        case QuestionPayload(text=text):
            quoted = "\n".join(f"> {line}" for line in text.splitlines())
            return (
                f"**Question** at {competency}, step `{step_or_drawing}`:\n\n{quoted}"
            )
        case DrawingPayload():
            return (
                f"**Drawing** `{step_or_drawing}` for {competency} {v}: "
                f"`{payload.png}` "
                f"({payload.png_bytes:,} bytes), "
                f"`{payload.snapshot}` ({payload.snapshot_bytes:,} bytes)"
            )
        case CheckPointsPayload(missed=missed):
            return (
                f"**Check points missed** on drawing `{step_or_drawing}`, "
                f"{competency} {v}: {', '.join(missed) or 'none'}"
            )
        case SelfAssessmentPayload(levels=levels):
            rated = ", ".join(f"{point} {it.level}" for point, it in levels.items())
            return (
                f"**Self-assessment** of {competency} {v}: {rated or 'no point rated'}"
            )
        case EvidencePlanPayload():
            confirmed = ", confirmed at the closing step" if payload.confirmed else ""
            confirmed += ", the draft untouched" if payload.drafted else ""
            snapshot = (
                ", with the Evidence panel as shown"
                if payload.evidence_panel_snapshot is not None
                else ""
            )
            declared = payload.declaration
            evidence = (
                f"; **Evidence Project** declared for {competency}: {declared.url}"
                if declared
                else ""
            )
            return (
                f"**Evidence Plan** for {competency} {v}{confirmed}{snapshot}{evidence}"
            )
        case DeclarationPayload():
            return f"**Evidence Project** declared for {_for(competency)} {v}"
        case WithdrawalPayload():
            return f"**Evidence Project** withdrawn for {_for(competency)} {v}"
        case EvidencePanelSnapshotPayload():
            return f"**Evidence panel** as seen at {competency}'s closing step {v}"
        case QuestionSetPayload(questions=questions):
            return f"**Question set** for the Eval {v}: {len(questions)} questions"
        case EvalAnswerPayload():
            said = ", I don't know" if payload.dont_know else ""
            linked = f", with the link {payload.link}" if payload.link else ""
            return f"**Eval answer** to {_answered(competency, payload)}{said}{linked}"
        case ProposalPayload():
            return (
                f"**Proposal**, by {payload.by}, on the Eval answer to "
                f"{_answered(competency, payload)}: {_proposed(payload)}"
            )
        case DeskNotePayload():
            return (
                f"**Desk note** on the Eval answer to {_answered(competency, payload)}"
            )
        case CanDoPayload():
            return (
                "**Can-do**, its proof the Eval answer to "
                f"{_question(competency, payload)}"
            )
        case SoloSessionPayload():
            return f"**Solo session** for the Eval {v}: {_solo(payload)}"
        case EvidenceRecordPayload(nothing_to_read=True):
            return (
                f"**Evidence reading's record**, {payload.standing} {v}: "
                "nothing to read"
            )
        case EvidenceRecordPayload():
            return (
                f"**Evidence reading's record**, {payload.standing} {v}: "
                + "; ".join(
                    f"{c.competency} {c.provisional_band}" for c in payload.competencies
                )
                + f"; on {len(payload.readings)} frozen readings"
                + f" and {len(payload.copied_readings)} copied readings"
            )
    raise ValueError(payload)


def _question(competency: str | None, about: OnAnEvalQuestion) -> str:
    return (
        f"question {about.question} of question set version "
        f"{about.question_set_version}, {competency}"
    )


def _answered(competency: str | None, about: OnAnEvalAnswer) -> str:
    follow_up = "the follow-up of " if about.follow_up else ""
    return f"{follow_up}{_question(competency, about)}"


def _proposed(proposal: ProposalPayload) -> str:
    said = (
        f"level {proposal.level}"
        if proposal.level is not None
        else f"{proposal.verdict}"
    )
    flags = [
        flag
        for flag, raised in (
            ("quote dropped", proposal.quote_dropped),
            ("borderline", proposal.borderline),
            ("strong after Defocus", proposal.strong_after_defocus),
            ("link read", proposal.link_read),
        )
        if raised
    ]
    return ", ".join([said, *flags])


def _solo(session: SoloSessionPayload) -> str:
    if session.break_ended_at is not None:
        return "back from the break"
    if session.break_started_at is not None:
        return "on the break"
    if session.started_at is not None:
        return f"started, on question set version {session.question_set_version}"
    return "allowed by the Instructor"


def _for(competency: str | None) -> str:
    return "every Competency" if competency is None else competency


def comment_body(
    competency: str | None,
    step_or_drawing: str | None,
    version: int,
    payload: Payload,
) -> str:
    block: dict[str, Any] = {"kind": payload.KIND, "competency": competency}
    if payload.KIND in _STEP_OR_DRAWING_FIELD:
        block[_STEP_OR_DRAWING_FIELD[payload.KIND]] = step_or_drawing
    block |= {"version": version, "payload": payload.stored()}
    data = json.dumps(block, ensure_ascii=False, separators=(", ", ": "))
    line = _line(competency, step_or_drawing, version, payload)
    if len(line) > LINE_CHARS:
        line = line[: LINE_CHARS - 1] + "…"
    return f"{line}\n\n```{FENCE}\n{data}\n```\n"


def comment_entry(comment: dict[str, Any], bot_login: str) -> Entry[Payload] | None:
    user = comment.get("user") or {}
    if user.get("type") != "Bot" or user.get("login") != bot_login:
        return None
    match = _BLOCK.search(comment.get("body") or "")
    if match is None:
        return None
    block = json.loads(match[1])
    try:
        kind = Kind(block["kind"])
        payload = read_payload(kind, block["payload"])
    except (ValueError, UnreadablePayload):
        return None
    step_or_drawing = (
        block.get(_STEP_OR_DRAWING_FIELD[kind])
        if kind in _STEP_OR_DRAWING_FIELD
        else None
    )
    return Entry(
        block["competency"],
        step_or_drawing,
        payload,
        block["version"],
        github_time(comment["created_at"]),
    )


def renumbered(entries: list[Entry[Payload]]) -> list[Entry[Payload]]:
    seen: dict[tuple[Any, ...], int] = {}
    out = []
    for entry in entries:
        seen[entry.series] = seen.get(entry.series, 0) + 1
        version = seen[entry.series]
        out.append(
            entry if entry.version == version else replace(entry, version=version)
        )
    return out


def github_time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _linked(evidence_project: str | None) -> str:
    if evidence_project is None:
        return "none named by the Roster"
    return f"[{evidence_project}](https://github.com/{evidence_project})"


def issue_header(student: Student) -> str:
    return (
        f"{_MARKER.format(student.github_id)}\n"
        f"**Student:** {student.name} (`{student.github_login}`)\n"
        f"**Group:** {student.group}\n"
        f"**Evidence Project:** {_linked(student.evidence_project)}\n\n"
        "Each comment below is one send from the Practice workspace: a line to read, "
        f"then a `{FENCE}` block the workspace reads back. Comments by people are "
        "ignored by it.\n"
    )
