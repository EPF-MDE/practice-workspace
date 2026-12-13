from pathlib import Path

import pytest
from conftest import MakeClient, sign_in
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import (
    answer_follow_up,
    answer_to_the_end,
    keep_record,
    label,
    points,
    propose,
    rows,
    student,
)
from defocus_helpers import came_back
from eval_path_helpers import (
    ADA,
    IDA_WITHOUT_A_SET,
    START,
    Clock,
    answer,
    answer_to_the_choice,
    post_set,
    post_sets,
    screen,
    start_eval,
)
from fastapi.testclient import TestClient

from app.settings import Settings
from app.store import DefocusPayload, EvalAnswerPayload, InMemoryStore

MARGARET = 1011
ALAN = 1041


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def test_a_row_shows_the_question_the_time_and_levels_against_the_reading_day(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    keep_record(store, ADA, "proposed", {"C1.a": "redo", "C1.b": "done"})
    clock = Clock()
    eval_ = start_eval(make_client, test_settings, store, clock)
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    screen(ada)
    clock.advance(60)
    answer(ada, 1)
    clock.advance(120)
    answer(ada, 2)
    clock.advance(30)
    propose(store, ADA, "C1", 1, point="C1.b", level="understand")
    propose(store, ADA, "C1", 2, point="C1.a", level="done", borderline=True)

    row = rows(eval_.instructor)["ada-willow"]

    assert row["stage"] == "answering"
    assert row["current"] == {
        "number": 3,
        "total": 9,
        "competency": "C1",
        "seconds_spent": 210,
        "budget_minutes": 50,
    }
    assert row["record"] == "proposed"
    assert row["defocus_seconds"] == 0
    first, second = points(row)[1], points(row)[2]
    assert (first["point"], first["level"], first["reading_day_level"]) == (
        "C1.b",
        label("understand"),
        label("done"),
    )
    assert first["against_reading_day"] == "below"
    assert (first["borderline"], first["strong_after_defocus"]) == (False, False)
    assert (second["level"], second["reading_day_level"]) == (
        label("done"),
        label("redo"),
    )
    assert second["against_reading_day"] == "above"
    assert second["borderline"] is True


def test_the_same_level_as_the_reading_day_and_a_validated_record(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    keep_record(store, ADA, "validated", {"C1.b": "redo"})
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    answer(eval_.student(ADA), 1)
    propose(store, ADA, "C1", 1, point="C1.b", level="redo", strong_after_defocus=True)

    row = rows(eval_.instructor)["ada-willow"]

    assert row["record"] == "validated"
    assert points(row)[1]["against_reading_day"] == "same"
    assert points(row)[1]["strong_after_defocus"] is True


def test_an_answer_without_a_proposal_shows_it_pending(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    answer(eval_.student(ADA), 1)

    before = rows(eval_.instructor)["ada-willow"]
    propose(store, ADA, "C1", 1, point="C1.b", level="redo")
    after = rows(eval_.instructor)["ada-willow"]

    assert [(p["question"], p["pending"], p["level"]) for p in before["points"]] == [
        (1, True, None)
    ]
    assert [(p["question"], p["pending"], p["level"]) for p in after["points"]] == [
        (1, False, label("redo"))
    ]


def test_a_follow_up_answered_gives_the_level_once_its_proposal_arrives(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    keep_record(store, ADA, "proposed", {"C1.a": "redo"})
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    answer(ada, 1)
    answer(ada, 2, link="https://github.com/ada-willow/lendly/pull/3")
    propose(store, ADA, "C1", 2, point="C1.a", level="redo")
    answer_follow_up(store, ADA, "C1", 2, START)

    waiting = points(rows(eval_.instructor)["ada-willow"])[2]
    propose(store, ADA, "C1", 2, follow_up=True, point="C1.a", level="done")
    settled = points(rows(eval_.instructor)["ada-willow"])[2]

    assert (waiting["level"], waiting["pending"], waiting["follow_up_pending"]) == (
        label("redo"),
        False,
        True,
    )
    assert waiting["against_reading_day"] == "same"
    assert (settled["level"], settled["follow_up_pending"]) == (label("done"), False)
    assert settled["against_reading_day"] == "above"


def test_a_yes_or_not_yet_proposal_shows_as_such_with_no_comparison(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    common = {
        "number": 1,
        "competency": "C1",
        "point": "C1.b",
        "type": "common",
        "wording": "Derive the number.",
        "expectation": {"done": "Derives it."},
    }
    justification = common | {
        "number": 2,
        "type": "justification",
        "wording": "Justify the Basic point.",
    }
    post_set(
        store,
        tmp_path / "sets",
        "ada-willow",
        {"questions": [common, justification]},
    )
    keep_record(store, ADA, "proposed", {"C1.b": "not-yet"})
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    answer(ada, 1)
    answer(ada, 2)
    propose(store, ADA, "C1", 2, point="C1.b", verdict="not-yet")

    justified = points(rows(eval_.instructor)["ada-willow"])[2]

    assert (justified["type"], justified["verdict"]) == ("justification", "not-yet")
    assert justified["level"] is None
    assert justified["reading_day_level"] is None
    assert justified["against_reading_day"] is None


def test_a_student_without_a_record_shows_levels_with_no_comparison(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    answer(eval_.student(ADA), 1)
    propose(store, ADA, "C1", 1, point="C1.b", level="done")

    row = rows(eval_.instructor)["ada-willow"]

    assert row["record"] is None
    assert points(row)[1]["level"] == label("done")
    assert points(row)[1]["reading_day_level"] is None
    assert points(row)[1]["against_reading_day"] is None


def test_the_total_defocus_adds_the_current_questions_to_the_stored_answers(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    for question, seconds in ((1, [30, 45]), (2, [15])):
        store.send_eval_answer(
            student(ADA),
            "C1",
            EvalAnswerPayload(
                question_set_version=1,
                question=question,
                text="My answer.",
                defocus=[DefocusPayload(seconds=s, reason="docs") for s in seconds],
                shown_at=START,
                sent_at=START,
            ),
        )

    ada = eval_.student(ADA)
    screen(ada)
    came_back(ada, 20)

    assert rows(eval_.instructor)["ada-willow"]["defocus_seconds"] == 110


def test_students_not_started_finished_or_without_a_set_are_told_apart(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())

    before = rows(eval_.instructor)
    eval_.change("Willow", "open")
    screen(eval_.student(MARGARET))
    answer_to_the_end(eval_, ALAN, "Willow")
    during = rows(eval_.instructor)

    assert {row["stage"] for row in before.values()} == {"not-started"}
    assert {
        login: during[login]["stage"]
        for login in ("ada-willow", "margaret-willow", "ida-willow", "alan-willow")
    } == {
        "ada-willow": "not-started",
        "margaret-willow": "answering",
        "ida-willow": "no-question-set",
        "alan-willow": "finished",
    }
    assert during["alan-willow"]["current"] is None
    assert len(during["alan-willow"]["points"]) == 9
    assert during["ida-willow"]["points"] == []
    assert student(IDA_WITHOUT_A_SET).group == "Willow"


def test_a_student_choosing_the_changed_constraint_or_to_finish_is_answering(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")

    _, shown = answer_to_the_choice(eval_, eval_.student(ADA))
    row = rows(eval_.instructor)["ada-willow"]

    assert shown["screen"] == "changed-constraint-or-finish"
    assert (row["stage"], row["current"]) == ("answering", None)


@pytest.mark.parametrize("who", [None, ADA])
def test_a_student_or_a_visitor_is_refused(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    who: int | None,
) -> None:
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    client = TestClient(eval_.instructor.app)
    if who is not None:
        sign_in(client, who)

    response = client.get("/api/instructor/groups/Willow/dashboard")

    assert response.status_code == (403 if who else 401)
    assert "rows" not in response.json()


def test_a_group_the_course_does_not_hold_is_not_found(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = start_eval(make_client, test_settings, store, Clock())

    response = eval_.instructor.get("/api/instructor/groups/Oak/dashboard")

    assert response.status_code == 404
