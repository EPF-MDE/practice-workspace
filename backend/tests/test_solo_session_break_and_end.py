from datetime import UTC, datetime

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import (
    ADA,
    Clock,
    answer,
    answer_until,
    post_sets,
    screen,
    start_eval,
)
from solo_session_helpers import (
    ON_THE_DAY,
    SECONDS_TO_MIDNIGHT,
    back,
    carry_on,
    session,
    started,
    take_break,
)

from app.settings import Settings
from app.store import InMemoryStore


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def test_the_break_is_offered_between_two_competencies_never_during_a_question(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    ada = started(eval_, ADA)

    first = screen(ada)
    during_a_question = take_break(ada)
    offered = answer_until(ada, "C2")

    assert first["screen"] == "question"
    assert during_a_question.status_code == 409
    assert offered == {"screen": "break-offered", "question": None, "rules": None}


def test_the_break_stops_the_students_clock_and_is_taken_once(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    ada = started(eval_, ADA)
    answer_until(ada, "C2")

    assert take_break(ada).status_code == 200
    on_break = session(ada)
    refused = ada.get("/api/eval/question")
    eval_.clock.advance(20 * 60)
    assert back(ada).json()["state"] == "open"
    screen(ada)
    eval_.clock.advance(30)
    question = screen(ada)["question"]

    assert on_break["state"] == "paused"
    assert on_break["back_at"] is None
    assert refused.status_code == 409
    assert (question["competency"], question["seconds_spent"]) == ("C2", 30)
    assert back(ada).status_code == 409
    assert answer_until(ada, "C3")["screen"] == "question"
    assert take_break(ada).status_code == 409


def test_a_student_who_carries_on_is_offered_the_break_at_the_next_boundary(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    ada = started(eval_, ADA)
    answer_until(ada, "C2")

    carried_on = carry_on(ada).json()
    next_boundary = answer_until(ada, "C3")

    assert carried_on["question"]["competency"] == "C2"
    assert next_boundary["screen"] == "break-offered"
    assert take_break(ada).status_code == 200


def test_a_restart_during_the_break_keeps_it(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    clock = Clock(ON_THE_DAY)
    eval_ = start_eval(make_client, test_settings, store, clock)
    ada = started(eval_, ADA)
    answer_until(ada, "C2")
    take_break(ada)

    restarted = start_eval(make_client, test_settings, store, clock)
    ada_after = restarted.student(ADA, ready=False)

    assert session(ada_after)["state"] == "paused"
    assert back(ada_after).json()["state"] == "open"


@pytest.mark.parametrize("on_break", [False, True])
def test_at_the_end_of_the_evals_date_a_running_session_closes_and_keeps_its_answers(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    on_break: bool,
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    ada = started(eval_, ADA)
    answer_until(ada, "C2")
    if on_break:
        take_break(ada)

    eval_.clock.advance(SECONDS_TO_MIDNIGHT - 1)
    still_open = session(ada)["state"]
    eval_.clock.advance(1)

    assert still_open == ("paused" if on_break else "open")
    assert session(ada)["state"] == "closed"
    assert ada.get("/api/eval/question").status_code == 409
    assert answer(ada, 4).status_code == 409
    assert back(ada).status_code == 409
    kept = eval_.instructor.get(f"/api/instructor/students/{ADA}/defocus").json()
    assert [a["question"] for a in kept] == [1, 2, 3]


def test_the_evals_date_ends_at_midnight_in_the_courses_time_zone_not_in_utc(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    ada = started(eval_, ADA)

    eval_.clock.now = datetime(2099, 4, 20, 21, 59, 59, tzinfo=UTC)
    before_midnight_in_paris = session(ada)["state"]
    eval_.clock.now = datetime(2099, 4, 20, 22, 0, tzinfo=UTC)

    assert before_midnight_in_paris == "open"
    assert session(ada)["state"] == "closed"
