from typing import Any

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import propose, rows
from eval_path_helpers import ADA, Clock, Eval, answer, post_sets, screen, start_eval
from fastapi.testclient import TestClient
from solo_session_helpers import ON_THE_DAY, carry_on, started

from app.settings import Settings
from app.store import InMemoryStore

MARGARET = 1011


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def debrief(eval_: Eval) -> Any:
    response = eval_.instructor.get("/api/instructor/groups/Willow/dashboard")
    assert response.status_code == 200, response.text
    return response.json()["debrief"]


def finish(student: TestClient) -> None:
    shown = screen(student)
    while shown["screen"] != "end":
        if shown["screen"] == "break-offered":
            shown = carry_on(student).json()
            continue
        sent = answer(student, shown["question"]["number"])
        assert sent.status_code == 200, sent.text
        shown = sent.json()


def test_a_solo_session_shows_in_its_groups_list_while_the_group_is_not_open(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    ada = started(eval_, ADA)
    answer(ada, 1)

    shown = rows(eval_.instructor)

    assert (shown["ada-willow"]["stage"], shown["ada-willow"]["solo_session"]) == (
        "answering",
        True,
    )
    assert shown["ada-willow"]["current"]["number"] == 2
    assert (
        shown["margaret-willow"]["stage"],
        shown["margaret-willow"]["solo_session"],
    ) == (
        "not-started",
        False,
    )
    detail = eval_.instructor.get(f"/api/instructor/groups/Willow/students/{ADA}")
    assert detail.status_code == 200, detail.text


def test_the_debrief_leaves_out_a_solo_session_until_it_is_finished(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    eval_.change("Willow", "open")
    answer(eval_.student(MARGARET), 1)
    propose(store, MARGARET, "C1", 1, point="C1.b", level="not-yet")
    eval_.change("Willow", "close")
    ada = started(eval_, ADA)
    answer(ada, 1)
    propose(store, ADA, "C1", 1, point="C1.b", level="not-yet")

    unfinished = debrief(eval_)
    finish(ada)
    finished = debrief(eval_)

    assert unfinished == {
        "points": [{"competency": "C1", "point": "C1.b", "students": 1}],
        "pending": 0,
    }
    assert finished == {
        "points": [{"competency": "C1", "point": "C1.b", "students": 2}],
        "pending": 8,
    }
