from collections.abc import Callable
from typing import Any

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import label
from eval_path_helpers import ADA, Clock
from machine_helpers import TOP, OnTheDay, keyed, on_the_day, texts

from app.settings import Settings

ALAN = 1041
FAILING = "Keeps failing."


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def day(make_client: MakeClient, test_settings: Settings) -> OnTheDay:
    day = on_the_day(make_client, keyed(test_settings), Clock())
    day.send(ADA, FAILING)
    return day


def reply_without(day: OnTheDay, batch: dict[str, Any], *failing: str) -> None:
    left_out = {
        sent["id"]: {"answer": "A99"}
        for sent in batch["document"]["answers"]
        if sent["answer"] in failing
    }
    day.machine.reply(batch, **left_out)


def left_out(day: OnTheDay) -> None:
    reply_without(day, day.machine.take(), FAILING)


def invalid(day: OnTheDay) -> None:
    day.machine.reply(day.machine.take(), A1={"level": "excellent"})


def lost(day: OnTheDay) -> None:
    day.machine.take()
    day.pass_time(180)


@pytest.mark.parametrize("fail", [left_out, invalid, lost])
def test_the_third_failure_sends_an_answer_to_the_end_then_alone(
    day: OnTheDay, fail: Callable[[OnTheDay], None]
) -> None:
    for _ in range(3):
        fail(day)
    day.send(ALAN, "Second.", "Third.")

    neighbours = day.machine.take()
    alone = day.machine.take()
    day.machine.reply(neighbours)
    day.pass_time(10)

    assert texts(neighbours) == ["Second.", "Third."]
    assert texts(alone) == [FAILING]
    assert [day.point("alan-willow", n)["level"] for n in (1, 2)] == [label(TOP)] * 2


def test_the_neighbours_of_a_failing_answer_wait_for_3_batches_at_most(
    make_client: MakeClient, test_settings: Settings
) -> None:
    one_answer_a_batch = keyed(test_settings, proposer_token_budget_per_call=1)
    day = on_the_day(make_client, one_answer_a_batch, Clock())
    day.send(ADA, FAILING, "Second.", "Third.")

    lent = []
    for _ in range(6):
        batch = day.machine.take()
        lent += texts(batch)
        reply_without(day, batch, FAILING)

    assert lent == [FAILING, FAILING, FAILING, "Second.", "Third.", FAILING]


def test_a_loan_that_runs_out_and_then_gets_bad_replies_is_one_failure(
    day: OnTheDay,
) -> None:
    first = day.machine.take()
    day.pass_time(180)
    second = day.machine.take()
    reply_without(day, first, FAILING)
    day.pass_time(180)
    reply_without(day, second, FAILING)
    reply_without(day, second, FAILING)
    day.send(ALAN, "Second.")

    assert texts(day.machine.take()) == [FAILING, "Second."]


def test_two_answers_set_aside_take_turns(day: OnTheDay) -> None:
    both = [FAILING, "Fails too."]
    day.send(ADA, "Fails too.")
    for _ in range(3):
        reply_without(day, day.machine.take(), *both)

    lent = []
    for _ in range(4):
        batch = day.machine.take()
        lent.append(texts(batch))
        reply_without(day, batch, *both)

    assert lent == [[FAILING], ["Fails too."]] * 2


def test_an_answer_set_aside_shows_on_the_dashboard_once_a_reply_is_valid(
    day: OnTheDay,
) -> None:
    for _ in range(3):
        left_out(day)
    pending = day.point("ada-willow", 1)["pending"]

    day.machine.reply(day.machine.take())
    day.pass_time(10)

    assert pending
    assert day.point("ada-willow", 1)["level"] == label(TOP)
