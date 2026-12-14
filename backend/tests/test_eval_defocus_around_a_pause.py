from collections.abc import Callable
from typing import Any, NamedTuple

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from defocus_helpers import beat, came_back
from eval_path_helpers import ADA, Clock, Eval, post_sets, screen, start_eval
from fastapi.testclient import TestClient

from app.settings import Settings
from app.store import InMemoryStore

PAUSE_AT = 12
RESUME_AT = 612
RESUME_NOTICED_AT = 615

type Send = Callable[[TestClient], Any]


def plain_heartbeat(student: TestClient) -> Any:
    return beat(student)


def back(seconds: int, since_back: int) -> Send:
    return lambda student: came_back(student, seconds, since_back=since_back)


def reloaded(since_back: int) -> Send:
    return lambda student: beat(student, from_last=True, since_back=since_back)


def once_noticed(send: Send) -> list[tuple[int, Send]]:
    return [(RESUME_NOTICED_AT, send), (RESUME_NOTICED_AT, plain_heartbeat)]


class Row(NamedTuple):
    sends: list[tuple[int, Send]]
    charged: int
    asks_why: int | None


ROWS: dict[str, Row] = {
    "leaves at 10, back at 100": Row(
        once_noticed(back(90, since_back=515)), charged=2, asks_why=None
    ),
    "leaves at 10, back at 614": Row(
        once_noticed(back(604, since_back=1)), charged=4, asks_why=None
    ),
    "leaves at 10, back at 620": Row(
        [(620, back(610, since_back=0))], charged=10, asks_why=10
    ),
    "leaves at 13, before the page notices the pause, back at 100": Row(
        once_noticed(back(87, since_back=515)), charged=0, asks_why=None
    ),
    "leaves at 100, back at 300": Row(
        once_noticed(back(200, since_back=315)), charged=0, asks_why=None
    ),
    "leaves at 100, back at 614": Row(
        once_noticed(back(514, since_back=1)), charged=2, asks_why=None
    ),
    "leaves at 100, back at 620": Row(
        [(620, back(520, since_back=0))], charged=8, asks_why=8
    ),
    "stays in the window": Row(
        [(RESUME_NOTICED_AT, plain_heartbeat)], charged=0, asks_why=None
    ),
    "reloads at 100, then stays in the window": Row(
        once_noticed(reloaded(since_back=515)), charged=12, asks_why=12
    ),
}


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


@pytest.mark.parametrize("row", ROWS, ids=list(ROWS))
def test_a_defocus_around_a_pause_is_charged_for_the_time_away_less_the_pause(
    eval_: Eval, row: str
) -> None:
    expected = ROWS[row]
    ada = eval_.student(ADA)
    screen(ada)
    beat(ada, from_last=True)
    reached = 0

    def at(second: int) -> None:
        nonlocal reached
        eval_.clock.advance(second - reached)
        reached = second

    at(PAUSE_AT)
    eval_.change("Willow", "pause")
    at(RESUME_AT)
    eval_.change("Willow", "resume")
    answered = None
    for second, send in expected.sends:
        at(second)
        answered = send(ada)

    assert answered == {
        "asks_why_seconds": expected.asks_why,
        "seconds_away": expected.charged,
    }
