from typing import Any

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import ADA, Clock, Eval, answer, post_sets, screen, start_eval
from fastapi.testclient import TestClient

from app.settings import Settings
from app.store import InMemoryStore


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def eval_(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> Eval:
    post_sets(store)
    started = start_eval(make_client, test_settings, store, Clock())
    started.change("Willow", "open")
    return started


def save_draft(student: TestClient, number: int, **draft: Any) -> Any:
    return student.put("/api/eval/draft", json={"number": number, **draft})


def test_a_draft_comes_back_with_its_question_and_makes_no_store_write(
    eval_: Eval, store: InMemoryStore
) -> None:
    ada = eval_.student(ADA)
    before = store.writes

    saved = save_draft(ada, 1, text="Half an answer", link="https://example.org")

    assert saved.status_code == 200, saved.text
    assert screen(ada)["question"]["draft"] == {
        "text": "Half an answer",
        "link": "https://example.org",
    }
    assert store.writes == before


def test_a_draft_survives_a_pause_and_saving_one_is_refused_while_paused(
    eval_: Eval,
) -> None:
    ada = eval_.student(ADA)
    save_draft(ada, 1, text="Before the break")

    eval_.change("Willow", "pause")
    refused = save_draft(ada, 1, text="During the break")
    eval_.change("Willow", "resume")

    assert refused.status_code == 409
    assert screen(ada)["question"]["draft"] == {
        "text": "Before the break",
        "link": "",
    }


def test_saving_a_draft_is_refused_before_the_session_opens(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())

    refused = save_draft(eval_.student(ADA), 1, text="Too early")

    assert refused.status_code == 409


def test_a_draft_is_gone_once_its_answer_is_stored(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    save_draft(ada, 1, text="My answer.")

    sent = answer(ada, 1)
    late = save_draft(ada, 1, text="After sending")

    assert sent.status_code == 200, sent.text
    assert sent.json()["question"]["draft"] is None
    assert late.status_code == 409
    assert screen(ada)["question"]["draft"] is None


def test_the_question_names_the_question_set_its_draft_belongs_to(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")

    assert screen(eval_.student(ADA))["question"]["question_set_version"] == 2
