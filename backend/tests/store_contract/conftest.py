from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from fake_github import FakeGitHub

from app.roster import Repository, Student
from app.store import (
    CanDoPayload,
    DeclarationPayload,
    DefocusPayload,
    DeskNotePayload,
    Entry,
    EvalAnswerPayload,
    EvalQuestionPayload,
    EvidencePlanPayload,
    EvidenceRecordPayload,
    GitHubStore,
    InMemoryStore,
    Kind,
    Payload,
    PointLevelPayload,
    ProposalPayload,
    QuestionSetPayload,
    QuestionType,
    ReadingToFreeze,
    SelfAssessmentPayload,
    SoloSessionPayload,
    Standing,
    Store,
)

ADA_OF_WILLOW = Student(
    1001, "ada-willow", "Ada Lovelace", "Willow", Repository("ada-willow/lendly")
)
GRACE_OF_CEDAR = Student(
    1002,
    "grace-cedar",
    "Grace Hopper",
    "Cedar",
    Repository("grace-cedar/skywatch"),
)


@pytest.fixture
def github() -> FakeGitHub:
    return FakeGitHub()


def github_store(github: FakeGitHub, label: str = "practice") -> GitHubStore:
    return GitHubStore(
        github.client(),
        github.repository,
        github.store_app_slug,
        label=label,
        sleep=lambda seconds: None,
    )


@pytest.fixture(params=["memory", "github"])
def store(request: pytest.FixtureRequest, github: FakeGitHub) -> Store:
    if request.param == "memory":
        return InMemoryStore()
    return github_store(github)


def declared(url: str, what_to_read: str = "n") -> DeclarationPayload:
    host, repository = url.removeprefix("https://").split(".com/")
    return DeclarationPayload.model_validate(
        {
            "url": url,
            "what_to_read": what_to_read,
            "repository_path": repository,
            "host": host,
            "access_when_declared": "gitlab" if host == "gitlab" else "readable",
        }
    )


def question_set(wording: str = "Why a queue?") -> QuestionSetPayload:
    return QuestionSetPayload(
        questions=[
            EvalQuestionPayload(
                number=1,
                competency="C1",
                point="C1.b",
                type=QuestionType.COMMON,
                section="the-queue",
                wording=wording,
                expectation={"redo": "names none", "done": "names the queue"},
                follow_up="Show it",
                follow_up_fallback="In the link you just gave, show it",
            ),
            EvalQuestionPayload(
                number=2,
                competency="C1",
                point="C1.a",
                reading_day_level="done",
                type=QuestionType.SHOW,
                section="the-retry",
                wording="Show where you retry, côté file",
                expectation={"done": "a retry with a bound"},
                follow_up="In this pull request, which line bounds it?",
                follow_up_fallback="In the link you just gave, show the bound",
                follow_up_link="https://github.com/ada/bakery/pull/3",
            ),
        ]
    )


def with_question_set(store: Store, who: Student) -> Store:
    if store.record(who).question_set(1) is None:
        store.send_question_set(who, question_set())
    return store


def evidence_record(
    standing: Standing = Standing.PROPOSED, reason: str = "A pull request, été"
) -> EvidenceRecordPayload:
    return EvidenceRecordPayload.model_validate(
        {
            "standing": standing,
            "competencies": [
                {
                    "competency": "C1",
                    "points": [
                        {
                            "point": "C1.a",
                            "level": "done",
                            "reason": reason,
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
        }
    )


LENDLY = Repository("Ada-Willow/Lendly")
NOTES = Repository("ada-willow/notes")
READING = (
    b'{\n "refs": {"branches": {"main": "a1b2c3"}},\n "x": "\xc3\xa9t\xc3\xa9"\n}\n'
)
TO_FREEZE = [ReadingToFreeze(LENDLY, READING), ReadingToFreeze(NOTES, b"{}\n")]

SHOWN = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
ANSWERED = datetime(2026, 6, 1, 9, 7, 30, tzinfo=UTC)
BREAK_STARTED = datetime(2026, 6, 1, 10, 30, tzinfo=UTC)

SENDS: dict[Kind, Callable[[Store, Student], Entry[Payload]]] = {
    Kind.ANSWER: lambda s, who: s.send_answer(
        who, "C1", "guided-calculation", {"sentence": "D ≤ 2 h", "unit": "h"}
    ),
    Kind.CHECK_POINTS: lambda s, who: s.send_missed_check_points(
        who, "C2", "redraw", ["queue", "retry"]
    ),
    Kind.SELF_ASSESSMENT: lambda s, who: s.send_self_assessment(
        who,
        "C1",
        SelfAssessmentPayload(
            levels={
                "C1.a": PointLevelPayload(
                    level="done", link="https://github.com/x/y/pull/3"
                ),
                "C1.b": PointLevelPayload(level="redo", link=None),
            },
            missed_check_points={"redraw": ["queue"]},
        ),
    ),
    Kind.EVIDENCE_PLAN: lambda s, who: s.send_evidence_plan(
        who,
        "C1",
        EvidencePlanPayload(
            text="Redo the gate\n\nC1.b, été",
            example="my README",
            confirmed=True,
            declaration=declared("https://github.com/ada/bakery", "été"),
            declared_for_this_competency=True,
            evidence_panel_snapshot={
                "competency": "C1",
                "facts": [{"point": "C1", "files": []}],
                "files_dropped": True,
            },
        ),
    ),
    Kind.DECLARATION: lambda s, who: s.send_declaration(
        who, "C2", declared("https://gitlab.com/a/b", "été")
    ),
    Kind.QUESTION: lambda s, who: s.send_question(
        who, "C1", "read-the-chain", "Why 10?\nAnd why ``` here?"
    ),
    Kind.EVIDENCE_PANEL_SNAPSHOT: lambda s, who: s.send_evidence_panel_snapshot(
        who, "C2", {"empty": False, "facts": [{"point": "C2.c"}]}
    ),
    Kind.QUESTION_SET: lambda s, who: s.send_question_set(who, question_set()),
    Kind.EVAL_ANSWER: lambda s, who: with_question_set(s, who).send_eval_answer(
        who,
        "C1",
        EvalAnswerPayload(
            question_set_version=1,
            question=2,
            follow_up=True,
            text="The bound is on line 12, été",
            link="https://github.com/ada/bakery/pull/3",
            defocus=[DefocusPayload(seconds=95, reason="read the docs")],
            shown_at=SHOWN,
            sent_at=ANSWERED,
        ),
    ),
    Kind.PROPOSAL: lambda s, who: with_question_set(s, who).send_proposal(
        who,
        "C1",
        ProposalPayload(
            by="AI",
            question_set_version=1,
            question=2,
            point="C1.a",
            level="done",
            quote_dropped=True,
            borderline=True,
            link_read=True,
            summary="Shows the retry.\nJustifies no bound yet.",
        ),
    ),
    Kind.EVIDENCE_RECORD: lambda s, who: s.send_evidence_record(
        who, evidence_record(), TO_FREEZE
    ),
    Kind.SOLO_SESSION: lambda s, who: s.send_solo_session(
        who,
        SoloSessionPayload(
            allowed_at=SHOWN,
            started_at=ANSWERED,
            question_set_version=2,
            break_started_at=BREAK_STARTED,
        ),
    ),
    Kind.DESK_NOTE: lambda s, who: with_question_set(s, who).send_desk_note(
        who,
        "C1",
        DeskNotePayload(
            question_set_version=1,
            question=2,
            asked="Which line bounds the retry?",
            settled_by="Showed line 12, été",
        ),
    ),
    Kind.CAN_DO: lambda s, who: with_question_set(s, who).send_can_do(
        who,
        "C1",
        CanDoPayload(question_set_version=1, question=2, i_can="bound a retry, été"),
    ),
}

PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4
SNAPSHOT: dict[str, Any] = {
    "document": {
        "store": {"shape:a": {"id": "shape:a", "props": {"text": "Côté file"}}},
        "schema": {},
    }
}
