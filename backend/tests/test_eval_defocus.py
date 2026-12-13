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


def beat(student: TestClient, from_last: bool = False) -> Any:
    response = student.post(
        "/api/eval/heartbeat", json={"from_last_heartbeat": from_last}
    )
    assert response.status_code == 200, response.text
    return response.json()


def came_back(student: TestClient, seconds: int) -> Any:
    response = student.post("/api/eval/defocus", json={"seconds": seconds})
    assert response.status_code == 200, response.text
    return response.json()


def because(student: TestClient, reason: str) -> Any:
    return student.post("/api/eval/defocus/reason", json={"reason": reason})


def stored_defocus(eval_: Eval, github_id: int) -> list[dict[str, Any]]:
    response = eval_.instructor.get(f"/api/instructor/students/{github_id}/defocus")
    assert response.status_code == 200, response.text
    stored: list[dict[str, Any]] = response.json()
    return stored


def at_the_desk(eval_: Eval, github_id: int, at: bool) -> Any:
    return eval_.instructor.put(
        f"/api/instructor/students/{github_id}/at-the-desk",
        json={"at_the_desk": at},
    )


def test_a_defocus_asks_why_and_is_stored_with_the_answer_it_interrupted(
    eval_: Eval,
) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    beat(ada, from_last=True)

    back = came_back(ada, 95)
    refused = answer(ada, 1)
    blank = because(ada, "  ")
    explained = because(ada, "read the docs")
    sent = answer(ada, 1)

    assert back == {"asks_why_seconds": 95, "seconds_away": 95}
    assert refused.status_code == 409
    assert blank.status_code == 422
    assert explained.json() == {"asks_why_seconds": None, "seconds_away": 95}
    assert sent.status_code == 200
    assert stored_defocus(eval_, ADA) == [
        {
            "question": 1,
            "follow_up": False,
            "defocus": [{"seconds": 95, "reason": "read the docs"}],
        }
    ]


def test_under_five_seconds_is_recorded_without_asking_why(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    screen(ada)

    back = came_back(ada, 4)
    sent = answer(ada, 1)
    next_question = beat(ada)

    assert back == {"asks_why_seconds": None, "seconds_away": 4}
    assert sent.status_code == 200
    assert next_question == {"asks_why_seconds": None, "seconds_away": 0}
    assert stored_defocus(eval_, ADA)[0]["defocus"] == [{"seconds": 4, "reason": ""}]


def test_a_reload_counts_as_a_defocus_from_the_last_heartbeat(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    beat(ada, from_last=True)
    eval_.clock.advance(15)
    beat(ada)
    eval_.clock.advance(40)

    reloaded = beat(ada, from_last=True)

    assert reloaded == {"asks_why_seconds": 40, "seconds_away": 40}


def test_regular_heartbeats_count_nothing_and_never_touch_the_store(
    eval_: Eval, store: InMemoryStore
) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    before = store.writes

    beats = [beat(ada, from_last=True)]
    for _ in range(4):
        eval_.clock.advance(15)
        beats.append(beat(ada))

    assert beats == [{"asks_why_seconds": None, "seconds_away": 0}] * 5
    assert store.writes == before


def test_nothing_counts_while_the_session_is_paused(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    beat(ada, from_last=True)
    eval_.clock.advance(10)
    eval_.change("Willow", "pause")
    refused = ada.post(
        "/api/eval/heartbeat", json={"from_last_heartbeat": False}
    ).status_code
    eval_.clock.advance(600)
    eval_.change("Willow", "resume")
    eval_.clock.advance(12)

    reloaded = beat(ada, from_last=True)

    assert refused == 409
    assert reloaded == {"asks_why_seconds": 22, "seconds_away": 22}


def test_nothing_counts_while_the_student_is_at_the_desk(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    beat(ada, from_last=True)

    marked = at_the_desk(eval_, ADA, True)
    eval_.clock.advance(120)
    while_there = came_back(ada, 120)
    unmarked = at_the_desk(eval_, ADA, False)
    eval_.clock.advance(3)
    reloaded = beat(ada, from_last=True)

    assert marked.json() == {"at_the_desk": True}
    assert while_there == {"asks_why_seconds": None, "seconds_away": 0}
    assert unmarked.json() == {"at_the_desk": False}
    assert reloaded == {"asks_why_seconds": None, "seconds_away": 3}


def test_only_the_instructor_marks_a_student_at_the_desk(eval_: Eval) -> None:
    ada = eval_.student(ADA)

    by_a_student = ada.put(
        f"/api/instructor/students/{ADA}/at-the-desk", json={"at_the_desk": True}
    )
    unknown = at_the_desk(eval_, 4242, True)

    assert by_a_student.status_code == 403
    assert unknown.status_code == 404


def test_each_defocus_stays_with_the_question_it_interrupted(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    came_back(ada, 3)
    answer(ada, 1)
    came_back(ada, 2)
    came_back(ada, 30)
    because(ada, "a call")
    answer(ada, 2)

    stored = stored_defocus(eval_, ADA)

    assert [(a["question"], a["defocus"]) for a in stored] == [
        (1, [{"seconds": 3, "reason": ""}]),
        (
            2,
            [{"seconds": 2, "reason": ""}, {"seconds": 30, "reason": "a call"}],
        ),
    ]


def test_a_follow_up_keeps_its_own_defocus_apart_from_its_question(
    eval_: Eval,
) -> None:
    ada = eval_.student(ADA)
    answer(ada, 1)
    came_back(ada, 3)
    asked = answer(ada, 2, link="https://github.com/ada-willow/lendly")
    on_the_follow_up = came_back(ada, 2)
    answer(ada, 2, follow_up=True)

    stored = stored_defocus(eval_, ADA)

    assert asked.json()["question"]["asked"] == "follow-up"
    assert on_the_follow_up == {"asks_why_seconds": None, "seconds_away": 2}
    assert [(a["question"], a["follow_up"], a["defocus"]) for a in stored][1:] == [
        (2, False, [{"seconds": 3, "reason": ""}]),
        (2, True, [{"seconds": 2, "reason": ""}]),
    ]
