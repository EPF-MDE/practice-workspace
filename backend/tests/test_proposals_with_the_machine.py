from typing import Any

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import label
from eval_path_helpers import ADA, Clock, post_sets
from machine_helpers import TOP, keyed, on_the_day, texts
from proposal_helpers import BY_LOGIN, proposals_of, walk

from app.roster import Student
from app.settings import Settings
from app.store import InMemoryStore

ALAN = 1041

ANSWERS_WITH_FOLLOW_UPS = 11


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def test_a_student_sees_the_same_with_the_machine_without_it_and_with_no_key(
    make_client: MakeClient, test_settings: Settings
) -> None:
    off = test_settings.model_copy(update={"proposer": "off"})
    seen, pending = [], []
    for settings, there in (
        (keyed(test_settings), True),
        (keyed(test_settings), False),
        (off, False),
    ):
        clock = Clock()
        day = on_the_day(make_client, settings, clock)
        ada = day.eval_.student(ADA)
        work = day.machine.work if there else lambda: None
        seen.append(walk(day.eval_, ada, day.proposals, clock, work))
        day.pass_time(60)
        pending.append(day.point("ada-willow", 1)["pending"])

    assert pending == [False, True, True]
    assert seen[0] == seen[1] == seen[2]
    assert not any("proposal" in response.lower() for response in seen[0])


def test_an_answer_makes_two_writes_and_polling_none(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    day = on_the_day(make_client, keyed(test_settings), clock, store)
    ada = day.eval_.student(ADA)
    before = store.writes

    walk(day.eval_, ada, day.proposals, clock, day.machine.work)
    for _ in range(100):
        day.machine.work()
        day.point("ada-willow", 1)
        day.pass_time(5)

    assert not any(day.point("ada-willow", n)["pending"] for n in range(1, 10))
    assert store.writes - before == 2 * ANSWERS_WITH_FOLLOW_UPS


def test_closing_a_session_lends_its_waiting_answers_and_none_twice(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    day = on_the_day(make_client, keyed(test_settings), clock)
    day.send(ALAN, "On loan.")
    on_loan = day.machine.take()
    elsewhere = on_the_day(make_client, keyed(test_settings), clock, day.store)
    elsewhere.send(ADA, "First.", "Second.")
    day.pass_time(10)
    assert day.machine.has_nothing_to_read()

    assert day.eval_.change("Willow", "close") == 200
    day.pass_time(1)
    found = day.machine.take()

    assert texts(found) == ["First.", "Second."]
    assert (day.machine.reply(found), day.machine.reply(on_loan)) == (2, 1)
    day.pass_time(60)
    assert day.machine.has_nothing_to_read()
    assert day.point("ada-willow", 2)["level"] == label(TOP)
    assert day.point("alan-willow", 1)["level"] == label(TOP)


class LaggingStore(InMemoryStore):
    stale_listing: Any = None

    def records(self, students: list[Student]) -> Any:
        return self.stale_listing or super().records(students)


def test_a_closing_that_reads_a_stale_listing_stores_no_second_proposal(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = LaggingStore(clock=clock)
    post_sets(store)
    day = on_the_day(make_client, keyed(test_settings), clock, store)
    day.send(ADA, "Twice as many.")
    before_the_proposal = store.records([BY_LOGIN["ada-willow"]])
    day.machine.work()
    day.pass_time(10)

    store.stale_listing = before_the_proposal
    assert day.eval_.change("Willow", "close") == 200
    day.pass_time(1)
    day.machine.work()
    day.pass_time(10)

    assert len(proposals_of(store, BY_LOGIN["ada-willow"])) == 1
