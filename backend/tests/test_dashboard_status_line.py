from typing import Any

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import ADA, GRACE, Clock, Eval, answer, post_sets, start_eval
from machine_helpers import Machine, OnTheDay, keyed, on_the_day
from solo_session_helpers import ON_THE_DAY, started

from app.settings import Settings
from app.store import InMemoryStore

ALAN = 1041


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def day(make_client: MakeClient, test_settings: Settings) -> OnTheDay:
    return on_the_day(make_client, keyed(test_settings), Clock())


def status(eval_: Eval, group: str = "Willow") -> tuple[int | None, int]:
    response = eval_.instructor.get(f"/api/instructor/groups/{group}/dashboard")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()["proposals"]
    return found["last_batch_asked_seconds_ago"], found["answers_waiting"]


def test_a_machine_that_never_got_a_batch_has_never_asked(day: OnTheDay) -> None:
    day.send(ADA, "First.")
    assert Machine(day.eval_.instructor, "a-wrong-key").ask().status_code == 401
    day.pass_time(60)

    assert status(day.eval_) == (None, 1)


def test_the_time_since_the_last_batch_asked_for_grows_until_the_next(
    day: OnTheDay,
) -> None:
    assert day.machine.has_nothing_to_read()
    day.pass_time(20)
    after_an_empty_queue = status(day.eval_)
    day.pass_time(180)
    once_the_machine_dropped_out = status(day.eval_)
    assert day.machine.has_nothing_to_read()

    assert after_an_empty_queue == (20, 0)
    assert once_the_machine_dropped_out == (200, 0)
    assert status(day.eval_) == (0, 0)


def test_an_answer_waits_until_its_proposal_is_stored(day: OnTheDay) -> None:
    day.send(ADA, "First.", "Second.")
    batch = day.machine.take()
    day.send(ALAN, "Third.")
    on_loan = status(day.eval_)[1]
    day.machine.reply(batch)
    handed_back = status(day.eval_)[1]
    day.pass_time(10)

    assert (on_loan, handed_back, status(day.eval_)[1]) == (3, 3, 1)


def test_each_group_counts_its_own_answers(day: OnTheDay) -> None:
    assert day.eval_.change("Cedar", "open") == 200
    day.send(ADA, "First.", "Second.")
    day.send(GRACE, "Third.")

    assert (status(day.eval_)[1], status(day.eval_, "Cedar")[1]) == (2, 1)


def test_an_unfinished_solo_session_counts_while_its_group_is_not_open(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, keyed(test_settings), store, Clock(ON_THE_DAY))
    sent = answer(started(eval_, ADA), 1)

    assert sent.status_code == 200, sent.text
    assert status(eval_) == (None, 1)
