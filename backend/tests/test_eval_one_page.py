import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from defocus_helpers import beat, because, came_back
from eval_path_helpers import ADA, Clock, Eval, post_sets, screen, start_eval

from app.settings import Settings
from app.store import InMemoryStore

FIRST_TAB = "first-tab"
SECOND_TAB = "second-tab"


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


def test_a_second_tab_is_refused_and_counts_nothing(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    beat(ada, from_last=True, page=FIRST_TAB)
    eval_.clock.advance(10)

    second = [
        ada.post(
            "/api/eval/heartbeat",
            json={"from_last_heartbeat": True, "page": SECOND_TAB},
        ),
        ada.post("/api/eval/defocus", json={"seconds": 60, "page": SECOND_TAB}),
        ada.post(
            "/api/eval/defocus/reason", json={"reason": "a call", "page": SECOND_TAB}
        ),
    ]
    eval_.clock.advance(5)
    first = beat(ada, page=FIRST_TAB)

    assert [r.status_code for r in second] == [423, 423, 423]
    assert "another tab" in second[0].json()["detail"]
    assert first == {"asks_why_seconds": None, "seconds_away": 0}


def test_the_first_tab_keeps_the_eval_while_it_beats(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    beat(ada, from_last=True, page=FIRST_TAB)
    statuses = []
    for _ in range(4):
        eval_.clock.advance(15)
        beat(ada, page=FIRST_TAB)
        statuses.append(
            ada.post(
                "/api/eval/heartbeat",
                json={"from_last_heartbeat": True, "page": SECOND_TAB},
            ).status_code
        )

    assert statuses == [423] * 4


def test_a_tab_takes_over_once_the_other_has_gone_quiet(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    beat(ada, from_last=True, page=FIRST_TAB)
    eval_.clock.advance(50)

    taken_over = beat(ada, from_last=True, page=SECOND_TAB)
    explained = because(ada, "my first tab crashed", page=SECOND_TAB)
    old_tab = ada.post("/api/eval/defocus", json={"seconds": 3, "page": FIRST_TAB})
    same_tab = came_back(ada, 2, page=SECOND_TAB)

    assert taken_over == {"asks_why_seconds": 50, "seconds_away": 50}
    assert explained.json() == {"asks_why_seconds": None, "seconds_away": 50}
    assert old_tab.status_code == 423
    assert same_tab == {"asks_why_seconds": None, "seconds_away": 52}


def test_a_reload_keeps_its_page_and_is_not_refused(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    screen(ada)
    beat(ada, from_last=True, page=FIRST_TAB)
    eval_.clock.advance(8)

    reloaded = beat(ada, from_last=True, page=FIRST_TAB)

    assert reloaded == {"asks_why_seconds": 8, "seconds_away": 8}
