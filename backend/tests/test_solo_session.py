import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import (
    ADA,
    GRACE,
    Clock,
    answer,
    answer_until,
    pass_the_rules_and_the_sample,
    post_sets,
    screen,
    start_eval,
)
from solo_session_helpers import (
    ON_THE_DAY,
    SECONDS_TO_MIDNIGHT,
    THE_DAY_BEFORE,
    allow,
    carry_on,
    session,
    start,
    started,
)

from app.settings import Settings
from app.store import InMemoryStore

MARGARET = 1011


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def test_a_student_not_allowed_has_no_solo_session_and_the_api_refuses_them(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    ada = eval_.student(ADA, ready=False)
    writes = store.writes

    refused = start(ada)

    assert session(ada)["solo_session"] is None
    assert refused.status_code == 403
    assert ada.get("/api/eval/question").status_code == 409
    assert store.writes == writes


def test_the_instructor_allows_a_named_student_and_only_the_instructor(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    margaret = eval_.student(MARGARET, ready=False)

    assert allow(eval_, ADA) == {
        "github_id": ADA,
        "name": "Ada Lovelace",
        "solo_session": "allowed",
    }
    by_a_student = margaret.post(f"/api/instructor/students/{MARGARET}/solo-session")
    unknown = eval_.instructor.post("/api/instructor/students/4242/solo-session")
    willow = eval_.instructor.get("/api/instructor/groups").json()["groups"][0]

    assert by_a_student.status_code == 403
    assert unknown.status_code == 404
    assert [s["solo_session"] for s in willow["students"][:2]] == [
        "allowed",
        "not-allowed",
    ]


def test_before_the_evals_date_the_page_says_when_and_the_start_is_refused(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(THE_DAY_BEFORE))
    allow(eval_, ADA)
    ada = eval_.student(ADA, ready=False)

    shown = session(ada)
    refused = start(ada)

    assert (shown["eval_day"], shown["solo_session"]) == (
        "20 April 2099",
        {"started": False, "can_start": False, "day_over": False},
    )
    assert refused.status_code == 409
    assert "20 April 2099" in refused.json()["detail"]
    eval_.clock.advance(60)
    assert session(ada)["solo_session"] == {
        "started": False,
        "can_start": True,
        "day_over": False,
    }


def test_after_the_evals_date_the_page_says_it_is_over_and_the_start_is_refused(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    allow(eval_, ADA)
    ada = eval_.student(ADA, ready=False)
    eval_.clock.advance(SECONDS_TO_MIDNIGHT)

    shown = session(ada)["solo_session"]

    assert shown == {"started": False, "can_start": False, "day_over": True}
    assert start(ada).status_code == 409


@pytest.mark.parametrize(
    "group_changes",
    [(), ("open",), ("open", "pause"), ("open", "close")],
    ids=["not-open", "open", "paused", "closed"],
)
def test_a_solo_session_runs_to_its_end_whatever_its_groups_session(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    group_changes: tuple[str, ...],
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    eval_.change("Cedar", "open")
    for change in group_changes:
        eval_.change("Willow", change)
    ada = started(eval_, ADA)

    shown = screen(ada)
    while shown["screen"] != "end":
        if shown["screen"] == "break-offered":
            shown = carry_on(ada).json()
            continue
        sent = answer(ada, shown["question"]["number"])
        assert sent.status_code == 200, sent.text
        shown = sent.json()

    assert session(ada)["state"] == "open"
    assert session(ada)["solo_session"] == {
        "started": True,
        "can_start": False,
        "day_over": False,
    }
    assert (
        len(eval_.instructor.get(f"/api/instructor/students/{ADA}/defocus").json()) == 9
    )


def test_a_second_press_and_a_restart_neither_start_again_nor_lose_an_answer(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    clock = Clock(ON_THE_DAY)
    eval_ = start_eval(make_client, test_settings, store, clock)
    ada = started(eval_, ADA)
    answer(ada, 1)
    writes = store.writes

    eval_.clock.advance(600)
    again = start(ada)
    restarted = start_eval(make_client, test_settings, store, clock)
    ada_after = restarted.student(ADA, ready=False)
    pressed_after = start(ada_after)

    assert again.status_code == pressed_after.status_code == 200
    assert store.writes == writes
    assert session(ada_after)["state"] == "open"
    assert screen(ada_after)["question"]["number"] == 2


def test_a_student_who_answered_with_their_group_keeps_that_question_set(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    answer(ada, 1)
    eval_.change("Willow", "close")
    post_sets(store)

    allow(eval_, ADA)
    assert start(ada).status_code == 200
    pass_the_rules_and_the_sample(ada)
    question = screen(ada)["question"]

    assert (question["number"], question["question_set_version"]) == (2, 1)


def test_a_student_with_no_question_set_cannot_start(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    allow(eval_, ADA)
    ada = eval_.student(ADA, ready=False)

    refused = start(ada)

    assert refused.status_code == 409
    assert session(ada)["solo_session"] == {
        "started": False,
        "can_start": True,
        "day_over": False,
    }


def test_the_groups_session_no_longer_touches_a_started_student(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    eval_.change("Willow", "open")
    ada = started(eval_, ADA)
    margaret = eval_.student(MARGARET)
    answer_until(ada, "C2")

    eval_.change("Willow", "pause")
    on_her_own = screen(ada)
    eval_.change("Willow", "close")

    assert margaret.get("/api/eval/question").status_code == 409
    assert on_her_own["screen"] == "break-offered"
    assert screen(ada)["screen"] == "break-offered"
    assert (
        eval_.student(GRACE, ready=False)
        .get("/api/eval/session")
        .json()["solo_session"]
        is None
    )
