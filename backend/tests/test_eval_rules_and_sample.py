from typing import Any

import pytest
from conftest import CountedStore, MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from defocus_helpers import beat
from eval_path_helpers import (
    ADA,
    GRACE,
    Clock,
    answer,
    fixture_set,
    post_sets,
    screen,
    start_eval,
)
from fastapi.testclient import TestClient

from app.settings import Settings
from app.store import InMemoryStore


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def passed(student: TestClient, screen_passed: str) -> dict[str, Any]:
    response = student.post("/api/eval/passed", json={"screen": screen_passed})
    assert response.status_code == 200, response.text
    shown: dict[str, Any] = response.json()
    return shown


def offered_questions(login: str) -> int:
    questions = fixture_set(login)["questions"]
    return sum(q["type"] != "changed-constraint" for q in questions)


@pytest.mark.parametrize(
    ("group", "github_id", "login"),
    [("Willow", ADA, "ada-willow"), ("Cedar", GRACE, "grace-cedar")],
)
def test_the_rules_then_the_sample_come_before_the_first_question_and_its_clock(
    make_client: MakeClient,
    test_settings: Settings,
    counted_store: CountedStore,
    group: str,
    github_id: int,
    login: str,
) -> None:
    store, writes = counted_store
    post_sets(store)
    clock = Clock()
    eval_ = start_eval(make_client, test_settings, store, clock)
    eval_.change(group, "open")
    student = eval_.student(github_id, ready=False)
    before = writes()

    rules = screen(student)
    clock.advance(120)
    passed(student, "rules")
    sample = screen(student)
    refused = answer(student, 1)
    clock.advance(120)
    first = passed(student, "sample")
    clock.advance(5)

    assert rules["screen"] == "rules"
    described = DEMO_COURSE.course.eval
    assert described is not None
    assert rules["rules"] == described.rules
    assert sample == {"screen": "sample", "question": None, "rules": None}
    assert refused.status_code == 409
    assert writes() == before
    assert first["question"]["number"] == 1
    assert first["question"]["total"] == offered_questions(login)
    assert first["question"]["seconds_spent"] == 0
    assert screen(student)["question"]["seconds_spent"] == 5


def test_a_screen_is_passed_only_while_it_is_shown(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA, ready=False)

    sample_first = ada.post("/api/eval/passed", json={"screen": "sample"})
    a_question = ada.post("/api/eval/passed", json={"screen": "question"})
    passed(ada, "rules")
    rules_again = ada.post("/api/eval/passed", json={"screen": "rules"})

    assert sample_first.status_code == 409
    assert a_question.status_code == 409
    assert rules_again.status_code == 409
    assert screen(ada)["screen"] == "sample"


def test_the_rules_and_the_sample_are_refused_unless_the_session_is_open(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    ada = eval_.student(ADA, ready=False)

    refused = ada.post("/api/eval/passed", json={"screen": "rules"})

    assert refused.status_code == 409
    eval_.change("Willow", "open")
    assert screen(ada)["screen"] == "rules"


def test_a_student_who_stored_an_answer_does_not_see_them_again(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    clock = Clock()
    eval_ = start_eval(make_client, test_settings, store, clock)
    eval_.change("Willow", "open")
    assert answer(eval_.student(ADA), 1).status_code == 200

    restarted = start_eval(make_client, test_settings, store, clock)
    restarted.change("Willow", "open")
    ada = restarted.student(ADA, ready=False)

    assert screen(ada)["question"]["number"] == 2


def test_time_on_the_sample_is_no_defocus_of_the_first_question(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    clock = Clock()
    eval_ = start_eval(make_client, test_settings, store, clock)
    eval_.change("Willow", "open")
    ada = eval_.student(ADA, ready=False)
    passed(ada, "rules")
    beat(ada)
    clock.advance(40)

    passed(ada, "sample")
    first = beat(ada, from_last=True)

    assert first["seconds_away"] == 0
