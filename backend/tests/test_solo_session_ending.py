import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from ending_helpers import answer_in_turn, ending, send_can_do
from eval_path_helpers import ADA, Clock, post_sets, start_eval
from solo_session_helpers import (
    ON_THE_DAY,
    SECONDS_TO_MIDNIGHT,
    allow,
    started,
)

from app.settings import Settings
from app.store import InMemoryStore


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def test_a_solo_session_closed_at_midnight_gives_the_ending(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    ada = started(eval_, ADA)
    answer_in_turn(ada, [{}])

    while_open = ada.get("/api/eval/ending").status_code
    eval_.clock.advance(SECONDS_TO_MIDNIGHT)

    assert while_open == 409
    assert ending(ada)["screen"] == "choice"
    assert send_can_do(ada, 1, "size a queue").status_code == 200


def test_a_solo_session_still_to_start_has_no_ending_until_the_day_is_over(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    allow(eval_, ADA)
    ada = eval_.student(ADA, ready=False)
    eval_.change("Willow", "open")
    eval_.change("Willow", "close")

    may_still_start = ada.get("/api/eval/ending").status_code
    eval_.clock.advance(SECONDS_TO_MIDNIGHT)

    assert may_still_start == 409
    assert ending(ada)["screen"] == "no-answer"
