from pathlib import Path
from typing import Any

import pytest
from conftest import MakeClient, sign_in
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import answer_follow_up, keep_record, propose
from eval_path_helpers import (
    ADA,
    START,
    Clock,
    Eval,
    answer,
    post_set,
    post_sets,
    start_eval,
)
from fastapi.testclient import TestClient

from app.settings import Settings
from app.store import InMemoryStore

MARGARET = 1011
ALAN = 1041
SESSION_MINUTES = 150
LAST_45_MINUTES = (SESSION_MINUTES - 45) * 60


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def debrief(eval_: Eval) -> Any:
    response = eval_.instructor.get("/api/instructor/groups/Willow/dashboard")
    assert response.status_code == 200, response.text
    return response.json()["debrief"]


def missed(eval_: Eval) -> dict[str, int]:
    return {
        f"{p['competency']}/{p['point']}": p["students"]
        for p in debrief(eval_)["points"]
    }


def opened(make_client: MakeClient, settings: Settings, store: InMemoryStore) -> Eval:
    eval_ = start_eval(make_client, settings, store, Clock())
    eval_.change("Willow", "open")
    return eval_


def test_the_debrief_shows_from_the_sessions_last_45_minutes(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)

    eval_.clock.advance(LAST_45_MINUTES - 1)
    before = debrief(eval_)
    eval_.clock.advance(1)
    from_then = debrief(eval_)

    assert before is None
    assert from_then == {"points": [], "pending": 0}


def test_a_pause_pushes_the_debrief_back_by_its_length(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)
    eval_.clock.advance(60 * 60)
    eval_.change("Willow", "pause")
    eval_.clock.advance(10 * 60)
    eval_.change("Willow", "resume")

    eval_.clock.advance(LAST_45_MINUTES - 70 * 60)
    on_the_plan = debrief(eval_)
    eval_.clock.advance(10 * 60)
    after_the_pause = debrief(eval_)

    assert on_the_plan is None
    assert after_the_pause is not None


def test_the_debrief_shows_once_the_session_closes(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)
    eval_.clock.advance(10 * 60)

    eval_.change("Willow", "close")

    assert debrief(eval_) == {"points": [], "pending": 0}


def test_its_last_minutes_are_an_instance_setting(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    settings = test_settings.model_copy(
        update={"debrief_minutes_before_the_end": SESSION_MINUTES}
    )
    eval_ = opened(make_client, settings, store)

    assert debrief(eval_) is not None


def test_a_point_is_missed_below_the_reading_day_or_at_the_lowest_level(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    keep_record(store, ADA, "proposed", {"C1.b": "done", "C1.a": "redo"})
    keep_record(store, ALAN, "proposed", {"C1.b": "redo", "C1.a": "redo"})
    eval_ = opened(make_client, test_settings, store)
    for github_id in (ADA, MARGARET, ALAN):
        student = eval_.student(github_id)
        assert answer(student, 1).status_code == 200
        assert answer(student, 2).status_code == 200
    propose(store, ADA, "C1", 1, point="C1.b", level="understand")
    propose(store, ADA, "C1", 2, point="C1.a", level="done")
    propose(store, MARGARET, "C1", 1, point="C1.b", level="not-yet")
    propose(store, MARGARET, "C1", 2, point="C1.a", level="understand")
    propose(store, ALAN, "C1", 1, point="C1.b", level="redo")
    propose(store, ALAN, "C1", 2, point="C1.a", level="understand")
    eval_.clock.advance(LAST_45_MINUTES)

    assert debrief(eval_) == {
        "points": [
            {"competency": "C1", "point": "C1.b", "students": 2},
            {"competency": "C1", "point": "C1.a", "students": 1},
        ],
        "pending": 0,
    }


def test_the_debrief_names_no_student(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)
    answer(eval_.student(ADA), 1)
    propose(store, ADA, "C1", 1, point="C1.b", level="not-yet")
    eval_.change("Willow", "close")

    shown = str(debrief(eval_))

    assert missed(eval_) == {"C1/C1.b": 1}
    assert not any(word in shown for word in ("ada", "Ada", "Lovelace", str(ADA)))


def _question(number: int, type_: str, **fields: Any) -> dict[str, Any]:
    return {
        "number": number,
        "competency": "C1",
        "point": "C1.b",
        "type": type_,
        "wording": f"Question {number}.",
        "expectation": {"done": "Derives it."},
    } | fields


def test_a_student_counts_once_per_point_with_the_level_the_dashboard_shows(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    post_set(
        store,
        tmp_path / "sets",
        "ada-willow",
        {"questions": [_question(1, "common"), _question(2, "course-material")]},
    )
    keep_record(store, ADA, "proposed", {"C1.b": "redo"})
    eval_ = opened(make_client, test_settings, store)
    ada = eval_.student(ADA)
    answer(ada, 1)
    answer(ada, 2)
    propose(store, ADA, "C1", 1, point="C1.b", level="understand")
    propose(store, ADA, "C1", 2, point="C1.b", level="not-yet")
    eval_.change("Willow", "close")

    assert missed(eval_) == {"C1/C1.b": 1}


def test_a_follow_ups_proposal_gives_the_points_level(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    keep_record(store, ADA, "proposed", {"C1.a": "done"})
    eval_ = opened(make_client, test_settings, store)
    ada = eval_.student(ADA)
    answer(ada, 1)
    answer(ada, 2, link="https://github.com/ada-willow/lendly/pull/3")
    propose(store, ADA, "C1", 1, point="C1.b", level="redo")
    propose(store, ADA, "C1", 2, point="C1.a", level="redo")
    answer_follow_up(store, ADA, "C1", 2, START)
    eval_.change("Willow", "close")

    waiting = debrief(eval_)
    propose(store, ADA, "C1", 2, follow_up=True, point="C1.a", level="done")
    settled = debrief(eval_)

    assert waiting == {
        "points": [{"competency": "C1", "point": "C1.a", "students": 1}],
        "pending": 1,
    }
    assert settled == {"points": [], "pending": 0}


def test_yes_or_not_yet_proposals_and_pending_answers_are_left_out(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    post_set(
        store,
        tmp_path / "sets",
        "ada-willow",
        {
            "questions": [
                _question(1, "common"),
                _question(2, "justification"),
                _question(3, "course-material", point="C1.c"),
            ]
        },
    )
    eval_ = opened(make_client, test_settings, store)
    ada = eval_.student(ADA)
    for number in (1, 2, 3):
        answer(ada, number)
    propose(store, ADA, "C1", 2, point="C1.b", verdict="not-yet")
    eval_.change("Willow", "close")

    assert debrief(eval_) == {"points": [], "pending": 2}


@pytest.mark.parametrize("who", [None, ADA])
def test_a_student_or_a_visitor_is_refused_the_debrief(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    who: int | None,
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)
    answer(eval_.student(ADA), 1)
    propose(store, ADA, "C1", 1, point="C1.b", level="not-yet")
    eval_.change("Willow", "close")
    client = TestClient(eval_.instructor.app)
    if who is not None:
        sign_in(client, who)

    response = client.get("/api/instructor/groups/Willow/dashboard")

    assert response.status_code == (403 if who else 401)
    assert "debrief" not in response.json()


def test_an_answer_waiting_for_its_yes_or_not_yet_counts_as_pending(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    post_set(
        store,
        tmp_path / "sets",
        "ada-willow",
        {"questions": [_question(1, "justification")]},
    )
    eval_ = opened(make_client, test_settings, store)
    answer(eval_.student(ADA), 1)
    eval_.change("Willow", "close")

    assert debrief(eval_) == {"points": [], "pending": 1}
