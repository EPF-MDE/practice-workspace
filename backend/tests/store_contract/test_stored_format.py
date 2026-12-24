from __future__ import annotations

import json
from typing import Any

import pytest
from fake_github import BOT, FakeGitHub
from pydantic import ValidationError

from app.store import (
    EVERY_COMPETENCY,
    DeclarationPayload,
    DrawingFiles,
    DrawingPayload,
    EvidencePlanPayload,
    Kind,
    QuestionPayload,
    SelfAssessmentPayload,
    WithdrawalPayload,
)

from .conftest import ADA_OF_WILLOW, PNG, READING, SENDS, SNAPSHOT, github_store

WRITTEN: dict[Kind, dict[str, Any]] = {
    Kind.ANSWER: {"fields": {"sentence": "D ≤ 2 h", "unit": "h"}},
    Kind.CHECK_POINTS: {"missed": ["queue", "retry"]},
    Kind.SELF_ASSESSMENT: {
        "levels": {
            "C1.a": {"level": "done", "link": "https://github.com/x/y/pull/3"},
            "C1.b": {"level": "redo", "link": None},
        },
        "missed_check_points": {"redraw": ["queue"]},
    },
    Kind.EVIDENCE_PLAN: {
        "text": "Redo the gate\n\nC1.b, été",
        "example": "my README",
        "confirmed": True,
        "declaration": {
            "url": "https://github.com/ada/bakery",
            "what_to_read": "été",
            "repository_path": "ada/bakery",
            "host": "github",
            "access_when_declared": "readable",
        },
        "declared_for_this_competency": True,
        "evidence_panel_snapshot": {
            "competency": "C1",
            "facts": [{"point": "C1", "files": []}],
            "files_dropped": True,
        },
    },
    Kind.DECLARATION: {
        "url": "https://gitlab.com/a/b",
        "what_to_read": "été",
        "repository_path": "a/b",
        "host": "gitlab",
        "access_when_declared": "gitlab",
    },
    Kind.QUESTION: {"text": "Why 10?\nAnd why ``` here?"},
    Kind.EVIDENCE_PANEL_SNAPSHOT: {"empty": False, "facts": [{"point": "C2.c"}]},
    Kind.QUESTION_SET: {
        "questions": [
            {
                "number": 1,
                "competency": "C1",
                "point": "C1.b",
                "type": "common",
                "section": "the-queue",
                "wording": "Why a queue?",
                "expectation": {"redo": "names none", "done": "names the queue"},
                "follow_up": "Show it",
                "follow_up_fallback": "In the link you just gave, show it",
            },
            {
                "number": 2,
                "competency": "C1",
                "point": "C1.a",
                "reading_day_level": "done",
                "type": "show",
                "section": "the-retry",
                "wording": "Show where you retry, côté file",
                "expectation": {"done": "a retry with a bound"},
                "follow_up": "In this pull request, which line bounds it?",
                "follow_up_fallback": "In the link you just gave, show the bound",
                "follow_up_link": "https://github.com/ada/bakery/pull/3",
            },
        ]
    },
    Kind.EVAL_ANSWER: {
        "question_set_version": 1,
        "question": 2,
        "follow_up": True,
        "text": "The bound is on line 12, été",
        "link": "https://github.com/ada/bakery/pull/3",
        "defocus": [{"seconds": 95, "reason": "read the docs"}],
        "shown_at": "2026-06-01T09:00:00Z",
        "sent_at": "2026-06-01T09:07:30Z",
    },
    Kind.PROPOSAL: {
        "by": "AI",
        "question_set_version": 1,
        "question": 2,
        "point": "C1.a",
        "level": "done",
        "quote_dropped": True,
        "borderline": True,
        "link_read": True,
        "summary": "Shows the retry.\nJustifies no bound yet.",
    },
    Kind.DESK_NOTE: {
        "question_set_version": 1,
        "question": 2,
        "asked": "Which line bounds the retry?",
        "settled_by": "Showed line 12, été",
    },
    Kind.SOLO_SESSION: {
        "allowed_at": "2026-06-01T09:00:00Z",
        "started_at": "2026-06-01T09:07:30Z",
        "question_set_version": 2,
        "break_started_at": "2026-06-01T10:30:00Z",
    },
    Kind.CAN_DO: {
        "question_set_version": 1,
        "question": 2,
        "i_can": "bound a retry, été",
    },
}

_ABOUT_AN_ANSWER = {Kind.EVAL_ANSWER, Kind.PROPOSAL, Kind.DESK_NOTE, Kind.CAN_DO}
_WRITTEN_WITH_A_COMMIT = {Kind.EVIDENCE_RECORD}


def _payloads(github: FakeGitHub) -> list[dict[str, Any]]:
    return [
        json.loads(c["body"].split("```json practice\n", 1)[1].split("\n```", 1)[0])[
            "payload"
        ]
        for c in github.comments[401]
    ]


@pytest.mark.parametrize("kind", [k for k in SENDS if k not in _WRITTEN_WITH_A_COMMIT])
def test_each_kind_is_written_as_the_json_it_always_was(
    github: FakeGitHub, kind: Kind
) -> None:
    SENDS[kind](github_store(github), ADA_OF_WILLOW)

    its_question_set = [WRITTEN[Kind.QUESTION_SET]] if kind in _ABOUT_AN_ANSWER else []
    assert _payloads(github) == [*its_question_set, WRITTEN[kind]]


def test_a_record_is_written_with_the_commit_holding_its_frozen_readings(
    github: FakeGitHub,
) -> None:
    SENDS[Kind.EVIDENCE_RECORD](github_store(github), ADA_OF_WILLOW)

    commit = github.branches["workspace-data"][-1][0]
    assert _payloads(github) == [
        {
            "standing": "proposed",
            "competencies": [
                {
                    "competency": "C1",
                    "points": [
                        {
                            "point": "C1.a",
                            "level": "done",
                            "reason": "A pull request, été",
                            "verification": "proven",
                        },
                        {
                            "point": "C1.b",
                            "level": "redo",
                            "reason": "Rated, nothing found",
                            "verification": "declared, not verified",
                        },
                    ],
                    "provisional_band": "Solid, to be justified",
                }
            ],
            "readings": [
                {
                    "repository": "Ada-Willow/Lendly",
                    "path": "frozen-readings/ada-willow/ada-willow/lendly.json",
                    "commit": commit,
                },
                {
                    "repository": "ada-willow/notes",
                    "path": "frozen-readings/ada-willow/ada-willow/notes.json",
                    "commit": commit,
                },
            ],
        }
    ]
    assert github.files(at=commit)[
        "frozen-readings/ada-willow/ada-willow/lendly.json"
    ] == (READING)


def test_a_field_left_at_its_default_is_not_written(github: FakeGitHub) -> None:
    store = github_store(github)
    store.send_evidence_plan(ADA_OF_WILLOW, "C1", EvidencePlanPayload(text="plan"))
    store.send_self_assessment(ADA_OF_WILLOW, "C1", SelfAssessmentPayload(levels={}))
    store.withdraw_declaration(ADA_OF_WILLOW, "C1")

    assert _payloads(github) == [{"text": "plan"}, {"levels": {}}, {}]


def test_a_drawing_is_written_with_the_commit_holding_its_files(
    github: FakeGitHub,
) -> None:
    github_store(github).send_drawing(ADA_OF_WILLOW, "C1", "redraw", PNG, SNAPSHOT)

    snapshot = json.dumps(SNAPSHOT, ensure_ascii=False, separators=(",", ":"))
    assert _payloads(github) == [
        {
            "png": "drawings/ada-willow/C1/redraw.png",
            "png_bytes": len(PNG),
            "snapshot": "drawings/ada-willow/C1/redraw.snapshot.json",
            "snapshot_bytes": len(snapshot.encode("utf-8")),
            "commit": github.branches["workspace-data"][-1][0],
        }
    ]


def _sent_before(github: FakeGitHub, block: dict[str, Any]) -> None:
    data = json.dumps(block, ensure_ascii=False, separators=(", ", ": "))
    github.comment_by_hand(
        401, f"A send\n\n```json practice\n{data}\n```\n", BOT["login"], "Bot"
    )


def test_entries_written_before_read_back_typed(github: FakeGitHub) -> None:
    github_store(github).open_record(ADA_OF_WILLOW)
    _sent_before(
        github,
        {
            "kind": "declaration",
            "competency": None,
            "version": 1,
            "payload": WRITTEN[Kind.DECLARATION],
        },
    )
    _sent_before(
        github,
        {
            "kind": "evidence-plan",
            "competency": "C1",
            "version": 1,
            "payload": {"text": "p", "drafted": True, "kept-by-an-old-engine": 1},
        },
    )
    _sent_before(
        github,
        {"kind": "declaration", "competency": None, "version": 2, "payload": {}},
    )

    record = github_store(github).record(ADA_OF_WILLOW)

    assert [type(e.payload) for e in record.entries] == [
        DeclarationPayload,
        EvidencePlanPayload,
        WithdrawalPayload,
    ]
    plan = record.latest(EvidencePlanPayload, "C1")
    assert plan is not None
    assert (plan.payload.text, plan.payload.drafted, plan.payload.confirmed) == (
        "p",
        True,
        False,
    )
    assert record.latest(WithdrawalPayload, EVERY_COMPETENCY) is not None
    assert record.declaration("C1") is None


def test_a_declaration_stored_under_its_former_names_reads_back(
    github: FakeGitHub,
) -> None:
    former = {
        "url": "https://gitlab.com/a/b",
        "note": "été",
        "repository": "a/b",
        "host": "gitlab",
        "access": "gitlab",
    }
    github_store(github).open_record(ADA_OF_WILLOW)
    _sent_before(
        github,
        {"kind": "declaration", "competency": None, "version": 1, "payload": former},
    )
    _sent_before(
        github,
        {
            "kind": "evidence-plan",
            "competency": "C1",
            "version": 1,
            "payload": {"text": "p", "declaration": former},
        },
    )

    record = github_store(github).record(ADA_OF_WILLOW)

    declaration = record.latest(DeclarationPayload, EVERY_COMPETENCY)
    plan = record.latest(EvidencePlanPayload, "C1")
    assert declaration is not None
    assert plan is not None
    assert declaration.payload.stored() == WRITTEN[Kind.DECLARATION]
    assert plan.payload.declaration == declaration.payload


ANOTHER_LINK = {
    "url": "https://drive.example/folder",
    "what_to_read": "été",
    "host": "other",
    "access_when_declared": "not-checkable",
}


def test_another_link_is_written_without_a_repository_alone_and_in_a_plan(
    github: FakeGitHub,
) -> None:
    store = github_store(github)
    declaration = DeclarationPayload.model_validate(ANOTHER_LINK)
    store.send_declaration(ADA_OF_WILLOW, "C1", declaration)
    store.send_evidence_plan(
        ADA_OF_WILLOW,
        "C2",
        EvidencePlanPayload(
            text="p", declaration=declaration, declared_for_this_competency=True
        ),
    )

    assert _payloads(github) == [
        ANOTHER_LINK,
        {
            "text": "p",
            "declaration": ANOTHER_LINK,
            "declared_for_this_competency": True,
        },
    ]
    record = github_store(github).record(ADA_OF_WILLOW)
    for competency in ("C1", "C2"):
        declared = record.declaration(competency)
        assert declared is not None
        assert declared.host == "other"
        assert declared.url == "https://drive.example/folder"
        assert declared.repository_path is None


@pytest.mark.parametrize("host", ["github", "gitlab"])
def test_a_repository_declared_without_its_path_is_refused(host: str) -> None:
    with pytest.raises(ValidationError):
        DeclarationPayload.model_validate(ANOTHER_LINK | {"host": host})


def test_a_drawing_written_without_its_commit_reads_from_the_data_branch(
    github: FakeGitHub,
) -> None:
    github_store(github).open_record(ADA_OF_WILLOW)
    github.commit_by_hand("workspace-data", "drawings/ada-willow/C1/redraw.png", PNG)
    github.commit_by_hand(
        "workspace-data", "drawings/ada-willow/C1/redraw.snapshot.json", b"{}"
    )
    _sent_before(
        github,
        {
            "kind": "drawing",
            "competency": "C1",
            "drawing": "redraw",
            "version": 1,
            "payload": {
                "png": "drawings/ada-willow/C1/redraw.png",
                "png_bytes": 3,
                "snapshot": "drawings/ada-willow/C1/redraw.snapshot.json",
                "snapshot_bytes": 2,
            },
        },
    )

    store = github_store(github)
    drawing = store.record(ADA_OF_WILLOW).latest(DrawingPayload, "C1", "redraw")

    assert drawing is not None
    assert drawing.payload.commit is None
    assert store.drawing(ADA_OF_WILLOW, "C1", "redraw") == DrawingFiles(PNG, {})


def test_a_send_whose_payload_does_not_parse_is_left_out(github: FakeGitHub) -> None:
    store = github_store(github)
    store.send_question(ADA_OF_WILLOW, "C1", "read-the-chain", "kept")
    _sent_before(
        github,
        {
            "kind": "question",
            "competency": "C1",
            "step": "read-the-chain",
            "version": 2,
            "payload": {"words": "not a question's payload"},
        },
    )

    questions = github_store(github).record(ADA_OF_WILLOW).all(QuestionPayload)

    assert [q.payload.text for q in questions] == ["kept"]
