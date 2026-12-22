import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import label
from eval_path_helpers import ADA, Clock
from machine_helpers import LOWEST, TOP, Machine, OnTheDay, keyed, on_the_day, texts

from app.settings import Settings

ALAN = 1041
ROUNDS = 5


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def day(make_client: MakeClient, test_settings: Settings) -> OnTheDay:
    day = on_the_day(make_client, keyed(test_settings), Clock())
    day.send(ADA, "First.", "Second.")
    return day


def test_a_batch_with_no_reply_is_lent_again_after_3_minutes_ahead_of_the_others(
    day: OnTheDay,
) -> None:
    lost = day.machine.take()
    day.clock.advance(1)
    day.send(ALAN, "Third.")
    day.pass_time(177)

    others = day.machine.take()
    before = day.machine.ask().status_code
    day.pass_time(1)
    again = day.machine.take()

    assert texts(others) == ["Third."]
    assert before == 204
    assert texts(again) == texts(lost) == ["First.", "Second."]
    assert again["id"] != lost["id"]


def test_the_answers_of_a_loan_that_ended_go_before_those_sent_since(
    day: OnTheDay,
) -> None:
    day.machine.take()
    day.send(ALAN, "Third.")
    day.pass_time(180)

    assert texts(day.machine.take()) == ["First.", "Second.", "Third."]


def test_a_late_reply_counts_and_its_answers_are_not_lent_again(day: OnTheDay) -> None:
    late = day.machine.take()
    day.pass_time(600)

    kept = day.machine.reply(late)
    day.pass_time(30)

    assert kept == 2
    assert day.machine.has_nothing_to_read()
    assert day.point("ada-willow", 1)["level"] == label(TOP)


def test_the_first_valid_proposal_wins_over_the_reply_of_the_next_loan(
    day: OnTheDay,
) -> None:
    late = day.machine.take()
    day.pass_time(180)
    current = day.machine.take()

    first = day.machine.reply(late, A2={"level": "excellent"})
    still_on_loan = day.machine.ask().status_code
    second = day.machine.reply(current, A1={"level": LOWEST}, A2={"level": LOWEST})
    day.pass_time(60)

    assert (first, still_on_loan, second) == (1, 204, 1)
    assert [day.point("ada-willow", n)["level"] for n in (1, 2)] == [
        label(TOP),
        label(LOWEST),
    ]


def test_a_second_reply_is_ignored_with_no_error_and_changes_no_level(
    day: OnTheDay,
) -> None:
    batch = day.machine.take()
    first = day.machine.reply(batch)

    at_once = day.machine.reply(batch, A1={"level": LOWEST}, A2={"level": LOWEST})
    day.pass_time(60)
    once_stored = day.machine.reply(batch, A1={"level": LOWEST}, A2={"level": LOWEST})
    day.pass_time(600)

    assert (first, at_once, once_stored) == (2, 0, 0)
    assert day.machine.has_nothing_to_read()
    assert [day.point("ada-willow", n)["level"] for n in (1, 2)] == [label(TOP)] * 2


def test_after_a_restart_the_old_batch_is_gone_and_its_answers_are_lent_again(
    make_client: MakeClient, test_settings: Settings, day: OnTheDay
) -> None:
    old = day.machine.take()

    restarted = on_the_day(make_client, keyed(test_settings), day.clock, day.store)

    again = restarted.machine.take()
    assert restarted.machine.hand_back(old["id"], "").status_code == 410
    assert texts(again) == texts(old)
    assert restarted.machine.reply(again) == 2
    restarted.pass_time(60)
    assert restarted.point("ada-willow", 2)["level"] == label(TOP)


def test_machines_asking_at_once_are_never_lent_the_same_answer(
    make_client: MakeClient, test_settings: Settings
) -> None:
    settings = keyed(test_settings, proposer_token_budget_per_call=1)
    day = on_the_day(make_client, settings, Clock())
    sent = [f"Answer {n}." for n in range(1, 7)]
    day.send(ADA, *sent[:3])
    day.send(ALAN, *sent[3:])
    machines = [Machine(day.eval_.instructor) for _ in range(len(sent))]

    with ThreadPoolExecutor(len(machines)) as at_once, switching_threads_often():
        for _ in range(ROUNDS):
            asked = list(at_once.map(lambda machine: machine.take(), machines))
            assert sorted(text for batch in asked for text in texts(batch)) == sent
            day.pass_time(180)


@contextmanager
def switching_threads_often() -> Iterator[None]:
    usual = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        yield
    finally:
        sys.setswitchinterval(usual)
