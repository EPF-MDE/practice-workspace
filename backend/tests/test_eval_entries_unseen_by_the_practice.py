from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from conftest import CountedStore, MakeClient, c1_levels, sign_in
from courses_under_test import CourseFolder, OnTheRoster
from fastapi.testclient import TestClient

from app.roster import Repository
from app.store import (
    CanDoPayload,
    CopiedReadingPayload,
    DefocusPayload,
    DeskNotePayload,
    EvalAnswerPayload,
    EvalQuestionPayload,
    EvidenceRecordPayload,
    ProposalPayload,
    QuestionSetPayload,
    QuestionType,
    ReadingToFreeze,
    Store,
)

COMPETENCIES = ["C1", "C2", "C3"]
SHOWN = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)


def _practice_responses(client: TestClient) -> list[Any]:
    paths = ["/api/me", "/api/course"]
    for competency in COMPETENCIES:
        paths += [
            f"/api/competencies/{competency}",
            f"/api/competencies/{competency}/evidence-panel",
        ]
    return [client.get(path).json() for path in paths]


def _sit_the_eval(store: Store, course: CourseFolder, student: OnTheRoster) -> None:
    who = course.on_the_roster(student)
    store.send_question_set(
        who,
        QuestionSetPayload(
            questions=[
                EvalQuestionPayload(
                    number=1,
                    competency="C1",
                    point="C1.a",
                    type=QuestionType.SHOW,
                    wording="Show it",
                    expectation={"done": "shown"},
                )
            ]
        ),
    )
    about = {"question_set_version": 1, "question": 1}
    store.send_eval_answer(
        who,
        "C1",
        EvalAnswerPayload.model_validate(
            about
            | {
                "text": "Here",
                "link": "https://github.com/ada/notes/pull/4",
                "defocus": [DefocusPayload(seconds=30, reason="docs")],
                "shown_at": SHOWN,
                "sent_at": SHOWN,
            }
        ),
    )
    store.send_proposal(
        who,
        "C1",
        ProposalPayload.model_validate(
            about
            | {"by": "AI", "point": "C1.a", "level": "done"}
            | {"quote": "Here", "summary": "s"}
        ),
    )
    store.send_desk_note(
        who,
        "C1",
        DeskNotePayload.model_validate(about | {"asked": "Where?", "settled_by": "l"}),
    )
    store.send_can_do(
        who, "C1", CanDoPayload.model_validate(about | {"i_can": "size a queue"})
    )


def test_no_practice_response_shows_or_counts_the_evals_entries(
    counted_store: CountedStore,
    make_client: MakeClient,
    course: CourseFolder,
    student: OnTheRoster,
) -> None:
    store = counted_store.store
    client = make_client(store=store)
    sign_in(client, student.github_id)
    assert client.post(
        "/api/competencies/C1/self-assessment", json=c1_levels(a="not-yet")
    ).is_success
    before = _practice_responses(client)

    _sit_the_eval(store, course, student)

    assert _practice_responses(client) == before


def _the_evidence_readings_record(
    course: CourseFolder, student: OnTheRoster
) -> EvidenceRecordPayload:
    return EvidenceRecordPayload.model_validate(
        {
            "standing": "validated",
            "competencies": [
                {
                    "competency": competency,
                    "points": [
                        {
                            "point": point.id,
                            "level": course.course.scale.top.id,
                            "reason": "A pull request",
                            "verification": "proven",
                        }
                        for point in course.course.competencies[competency]
                        .content.for_group(student.group)
                        .points
                    ],
                    "provisional_band": "Solid, to be justified",
                }
                for competency in COMPETENCIES
            ],
        }
    )


def test_no_practice_response_shows_or_counts_the_evidence_readings_record(
    counted_store: CountedStore,
    make_client: MakeClient,
    course: CourseFolder,
    student: OnTheRoster,
) -> None:
    store = counted_store.store
    client = make_client(store=store)
    sign_in(client, student.github_id)
    assert client.post(
        "/api/competencies/C1/self-assessment", json=c1_levels(a="not-yet")
    ).is_success
    before = _practice_responses(client)

    store.send_evidence_record(
        course.on_the_roster(student),
        _the_evidence_readings_record(course, student),
        [ReadingToFreeze(Repository("ada/notes"), b"{}")],
    )

    assert _practice_responses(client) == before


def test_no_practice_response_shows_or_counts_a_copied_reading_or_a_record_on_it(
    counted_store: CountedStore,
    make_client: MakeClient,
    course: CourseFolder,
    student: OnTheRoster,
) -> None:
    store = counted_store.store
    client = make_client(store=store)
    sign_in(client, student.github_id)
    before = _practice_responses(client)

    copied = store.send_copied_reading(
        course.on_the_roster(student),
        CopiedReadingPayload.model_validate(
            {
                "link": "https://drive.example.org/folders/abc",
                "copied_at": SHOWN,
                "competencies": ["C1"],
                "files": [{"path": "talk.mp4", "sha256": "a1" * 32}],
                "facts": [],
            }
        ),
    )

    assert _practice_responses(client) == before

    store.send_evidence_record(
        course.on_the_roster(student),
        _the_evidence_readings_record(course, student).model_copy(
            update={"copied_readings": [copied.path]}
        ),
        [],
    )

    assert _practice_responses(client) == before
