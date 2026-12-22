import json
from pathlib import Path
from typing import Any

import pytest
from conftest import MakeClient, sign_in
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import propose, student
from eval_path_helpers import ADA, Clock, Eval, answer, post_sets, start_eval
from fastapi.testclient import TestClient

from app.settings import Settings
from app.store import InMemoryStore

MARGARET = 1011
ALAN = 1041
WILLOW = (ADA, MARGARET, ALAN)
SESSION_MINUTES = 150
LAST_45_MINUTES = (SESSION_MINUTES - 45) * 60
VIEW = "/api/instructor/groups/Willow/debrief"


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def opened(make_client: MakeClient, settings: Settings, store: InMemoryStore) -> Eval:
    eval_ = start_eval(make_client, settings, store, Clock())
    eval_.change("Willow", "open")
    return eval_


def view(eval_: Eval) -> Any:
    response = eval_.instructor.get(VIEW)
    assert response.status_code == 200, response.text
    return response.json()


def points(eval_: Eval) -> dict[str, dict[str, Any]]:
    return {
        point["point"]: point
        for competency in view(eval_)["competencies"]
        for point in competency["points"]
    }


def counts(point: dict[str, Any]) -> dict[str, int] | None:
    levels = point["levels"]
    return None if levels is None else {c["level"]: c["students"] for c in levels}


def _question(number: int, type_: str, point: str = "C1.b") -> dict[str, Any]:
    return {
        "number": number,
        "competency": "C1",
        "point": point,
        "type": type_,
        "wording": f"Question {number}.",
        "expectation": {"done": "Derives it."},
    }


def post_the_same_set(
    store: InMemoryStore, folder: Path, questions: list[dict[str, Any]]
) -> None:
    folder.mkdir()
    for github_id in WILLOW:
        (folder / f"{student(github_id).github_login}.json").write_text(
            json.dumps({"questions": questions}), encoding="utf-8"
        )
    post_sets(store, folder)


def test_each_point_counts_its_students_at_each_level_in_the_scales_order(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)
    for github_id in WILLOW:
        answer(eval_.student(github_id), 1)
    propose(store, ADA, "C1", 1, point="C1.b", level="understand")
    propose(store, MARGARET, "C1", 1, point="C1.b", level="understand")
    propose(store, ALAN, "C1", 1, point="C1.b", level="done")
    eval_.change("Willow", "close")

    c1_b = points(eval_)["C1.b"]

    assert [(c["level"], c["label"]) for c in c1_b["levels"]] == [
        (level.id, level.label) for level in DEMO_COURSE.course.scale.levels
    ]
    assert counts(c1_b) == {"not-yet": 0, "understand": 2, "redo": 0, "done": 1}
    assert c1_b["pending"] == 0


def test_points_are_grouped_by_competency_with_their_statements(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)
    eval_.change("Willow", "close")
    course = DEMO_COURSE.course

    shown = view(eval_)["competencies"]

    assert [
        (
            c["competency"],
            c["title"],
            [(p["point"], p["statement_html"]) for p in c["points"]],
        )
        for c in shown
    ] == [
        (
            c.id,
            c.title,
            [(p.id, p.statement_html) for p in c.content.for_group("Willow").points],
        )
        for c in course.competencies.values()
    ]


def test_a_point_with_fewer_than_3_students_with_a_level_shows_no_levels(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)
    for github_id in WILLOW:
        answer(eval_.student(github_id), 1)
    propose(store, ADA, "C1", 1, point="C1.b", level="understand")
    propose(store, MARGARET, "C1", 1, point="C1.b", level="done")
    eval_.change("Willow", "close")

    c1_b = points(eval_)["C1.b"]

    assert c1_b["levels"] is None
    assert c1_b["pending"] == 1
    assert view(eval_)["fewest_students_shown"] == 3


def test_a_student_counts_once_with_the_latest_question_that_has_a_level(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    post_the_same_set(
        store,
        tmp_path / "sets",
        [_question(1, "common"), _question(2, "course-material")],
    )
    eval_ = opened(make_client, test_settings, store)
    for github_id in WILLOW:
        answer(eval_.student(github_id), 1)
        answer(eval_.student(github_id), 2)
        propose(store, github_id, "C1", 1, point="C1.b", level="not-yet")
    propose(store, ADA, "C1", 2, point="C1.b", level="done")
    propose(store, MARGARET, "C1", 2, point="C1.b", level="redo")
    eval_.change("Willow", "close")

    c1_b = points(eval_)["C1.b"]

    assert counts(c1_b) == {"not-yet": 1, "understand": 0, "redo": 1, "done": 1}
    assert c1_b["pending"] == 1


def test_a_later_question_taking_a_verdict_leaves_the_earlier_level_standing(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    post_the_same_set(
        store,
        tmp_path / "sets",
        [_question(1, "common"), _question(2, "justification")],
    )
    eval_ = opened(make_client, test_settings, store)
    for github_id in WILLOW:
        answer(eval_.student(github_id), 1)
        answer(eval_.student(github_id), 2)
        propose(store, github_id, "C1", 1, point="C1.b", level="redo")
        propose(store, github_id, "C1", 2, point="C1.b", verdict="not-yet")
    eval_.change("Willow", "close")

    c1_b = points(eval_)["C1.b"]

    assert counts(c1_b) == {"not-yet": 0, "understand": 0, "redo": 3, "done": 0}
    assert c1_b["pending"] == 0


def test_yes_or_not_yet_proposals_are_left_out(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    post_the_same_set(store, tmp_path / "sets", [_question(1, "justification")])
    eval_ = opened(make_client, test_settings, store)
    for github_id in WILLOW:
        answer(eval_.student(github_id), 1)
        propose(store, github_id, "C1", 1, point="C1.b", verdict="yes")
    eval_.change("Willow", "close")

    c1_b = points(eval_)["C1.b"]

    assert c1_b["levels"] is None
    assert c1_b["pending"] == 0


def test_the_view_is_refused_until_the_debrief_is_due(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)

    eval_.clock.advance(LAST_45_MINUTES - 1)
    before = eval_.instructor.get(VIEW)
    eval_.clock.advance(1)
    from_then = eval_.instructor.get(VIEW)

    assert before.status_code == 409
    assert from_then.status_code == 200


def test_the_view_names_no_student_and_holds_no_answer(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)
    for github_id in WILLOW:
        answer(eval_.student(github_id), 1, text="Quarantined phrase.")
        propose(store, github_id, "C1", 1, point="C1.b", level="redo")
    eval_.change("Willow", "close")

    shown = eval_.instructor.get(VIEW).text

    assert counts(points(eval_)["C1.b"]) == {
        "not-yet": 0,
        "understand": 0,
        "redo": 3,
        "done": 0,
    }
    for github_id in WILLOW:
        someone = student(github_id)
        for word in (someone.name, someone.github_login, str(someone.github_id)):
            assert word not in shown
    assert "Quarantined phrase" not in shown


@pytest.mark.parametrize("who", [None, ADA])
def test_a_student_or_a_visitor_is_refused_the_view(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    who: int | None,
) -> None:
    post_sets(store)
    eval_ = opened(make_client, test_settings, store)
    eval_.change("Willow", "close")
    client = TestClient(eval_.instructor.app)
    if who is not None:
        sign_in(client, who)

    response = client.get(VIEW)

    assert response.status_code == (403 if who else 401)
    assert "competencies" not in response.json()
