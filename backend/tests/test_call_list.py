from pathlib import Path
from typing import Any

import pytest
from call_list_helpers import (
    ALAN,
    JOAN,
    JUSTIFIED,
    MARGARET,
    NAMES,
    call_list,
    mark_at_the_desk,
    open_on,
    open_willow,
    open_willow_with_a_set_each,
    sent,
    to_call,
)
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import keep_record, label, propose
from desk_helpers import note
from eval_path_helpers import (
    ADA,
    Clock,
    Eval,
    answer,
    fixture_set,
    post_sets,
    start_eval,
)
from solo_session_helpers import ON_THE_DAY, started

from app.settings import Settings
from app.store import InMemoryStore

LENDLY = "https://github.com/ada-willow/lendly"
STRONG: dict[str, Any] = {"level": "done", "strong_after_defocus": True}
BORDERLINE: dict[str, Any] = {"level": "redo", "borderline": True}
BELOW: dict[str, Any] = {"level": "not-yet"}


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def eval_(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> Eval:
    for github_id in NAMES:
        keep_record(
            store,
            github_id,
            "validated",
            {"C1.a": "redo", "C1.b": "redo", "C1.c": "redo"},
        )
    return open_willow_with_a_set_each(
        make_client, test_settings, store, tmp_path / "sets"
    )


def test_a_student_with_no_question_set_is_called_with_nothing_to_ask(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = open_willow(make_client, test_settings, store)

    called = call_list(eval_)["to_call"]

    assert "Ida Rhodes" in [c["name"] for c in called]
    assert not {NAMES[ADA], NAMES[MARGARET]} & {c["name"] for c in called}
    assert [c["call"] for c in called] == [
        {"reason": "no-question-set", "point": None, "to_ask_at_the_desk": None}
    ] * len(called)


@pytest.mark.parametrize(
    ("proposed", "reason"),
    [
        (STRONG, "strong-after-defocus"),
        (BORDERLINE, "borderline"),
        (BELOW, "below-reading-day"),
    ],
)
def test_a_proposal_calls_its_student_with_the_point_and_the_question_to_ask(
    eval_: Eval, store: InMemoryStore, proposed: dict[str, Any], reason: str
) -> None:
    sent(eval_, ADA, 1)
    propose(store, ADA, "C1", 1, point="C1.b", **proposed)

    (called,) = call_list(eval_)["to_call"]

    assert (called["name"], called["github_id"]) == (NAMES[ADA], ADA)
    assert called["call"]["reason"] == reason
    point = called["call"]["point"]
    assert (point["question"], point["competency"], point["point"]) == (1, "C1", "C1.b")
    assert (point["level"], point["reading_day_level"]) == (
        label(proposed["level"]),
        label("redo"),
    )
    written = fixture_set("ada-willow")["questions"][0]
    assert called["call"]["to_ask_at_the_desk"] == written["follow_up"]


def test_a_justification_calls_its_student_when_it_is_read_not_yet(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    eval_ = open_on(
        make_client,
        test_settings,
        store,
        tmp_path / "sets",
        type="justification",
        expectation=JUSTIFIED,
    )
    propose(store, ADA, "C1", 1, point="C1.b", verdict="not-yet")
    not_yet = to_call(eval_)
    propose(store, ADA, "C1", 1, point="C1.b", verdict="yes")

    assert (NAMES[ADA], "not-justified", 1) in not_yet
    assert NAMES[ADA] not in [name for name, _, _ in to_call(eval_)]


def test_an_answer_at_its_reading_day_level_or_with_no_proposal_calls_nobody(
    eval_: Eval, store: InMemoryStore
) -> None:
    sent(eval_, ADA, 1, 2, 3)
    propose(store, ADA, "C1", 1, point="C1.b", level="redo")
    propose(store, ADA, "C1", 2, point="C1.a", level="done")

    assert call_list(eval_) == {"at_the_desk": [], "to_call": []}


def test_the_reasons_come_most_urgent_first_whatever_the_wait(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    post_sets(store)
    keep_record(store, ADA, "validated", {"C1.b": "redo"})
    eval_ = open_willow(make_client, test_settings, store)
    for github_id, proposed in (
        (ADA, BELOW),
        (MARGARET, BORDERLINE),
        (ALAN, STRONG),
    ):
        sent(eval_, github_id, 1)
        propose(store, github_id, "C1", 1, point="C1.b", **proposed)

    found = to_call(eval_)

    assert {reason for _, reason, _ in found[:-3]} == {"no-question-set"}
    assert found[-3:] == [
        (NAMES[ALAN], "strong-after-defocus", 1),
        (NAMES[MARGARET], "borderline", 1),
        (NAMES[ADA], "below-reading-day", 1),
    ]


def test_among_equals_the_one_who_answered_first_comes_first(
    eval_: Eval, store: InMemoryStore
) -> None:
    for github_id in (JOAN, ADA, MARGARET):
        sent(eval_, github_id, 1)
    for github_id in (ADA, MARGARET, JOAN):
        propose(store, github_id, "C1", 1, point="C1.b", **BORDERLINE)

    assert [name for name, _, _ in to_call(eval_)] == [
        NAMES[JOAN],
        NAMES[ADA],
        NAMES[MARGARET],
    ]


def test_a_student_has_one_line_for_their_most_urgent_then_oldest_answer(
    eval_: Eval, store: InMemoryStore
) -> None:
    sent(eval_, ADA, 1, 2, 3)
    propose(store, ADA, "C1", 1, point="C1.b", **BELOW)
    propose(store, ADA, "C1", 3, point="C1.c", **BORDERLINE)
    the_third = to_call(eval_)
    propose(store, ADA, "C1", 2, point="C1.a", borderline=True, **STRONG)
    the_second = to_call(eval_)

    assert the_third == [(NAMES[ADA], "borderline", 3)]
    assert the_second == [(NAMES[ADA], "strong-after-defocus", 2)]


def test_a_desk_note_settles_its_answer_and_leaves_the_next_reason(
    eval_: Eval, store: InMemoryStore
) -> None:
    sent(eval_, ADA, 1, 2)
    propose(store, ADA, "C1", 1, point="C1.b", **BORDERLINE)
    propose(store, ADA, "C1", 2, point="C1.a", **BELOW)

    assert note(eval_.instructor, ADA, 1).status_code == 200
    after_one = to_call(eval_)
    assert note(eval_.instructor, ADA, 2).status_code == 200

    assert after_one == [(NAMES[ADA], "below-reading-day", 2)]
    assert to_call(eval_) == []


def test_a_follow_up_shown_leaves_no_question_to_ask_and_its_own_note_settles_it(
    eval_: Eval, store: InMemoryStore
) -> None:
    sent(eval_, ADA, 1)
    sent(eval_, ADA, 2, link=LENDLY)
    propose(store, ADA, "C1", 2, point="C1.a", **BORDERLINE)
    note(eval_.instructor, ADA, 2)
    settled = to_call(eval_)
    sent(eval_, ADA, 2, follow_up=True)
    propose(store, ADA, "C1", 2, follow_up=True, point="C1.a", **BELOW)
    (called,) = call_list(eval_)["to_call"]
    note(eval_.instructor, ADA, 2, follow_up=True)

    assert settled == []
    assert called["call"]["reason"] == "below-reading-day"
    assert called["call"]["to_ask_at_the_desk"] is None
    assert to_call(eval_) == []


def test_a_student_at_the_desk_is_not_to_call_but_shows_there_with_their_reason(
    eval_: Eval, store: InMemoryStore
) -> None:
    for github_id in (ADA, MARGARET):
        sent(eval_, github_id, 1)
        propose(store, github_id, "C1", 1, point="C1.b", **BORDERLINE)
    mark_at_the_desk(eval_, ADA, True)
    mark_at_the_desk(eval_, JOAN, True)
    there = call_list(eval_)
    mark_at_the_desk(eval_, ADA, False)

    assert [c["name"] for c in there["to_call"]] == [NAMES[MARGARET]]
    assert [
        (s["name"], s["call"] and s["call"]["reason"]) for s in there["at_the_desk"]
    ] == [(NAMES[ADA], "borderline"), (NAMES[JOAN], None)]
    assert [name for name, _, _ in to_call(eval_)] == [NAMES[ADA], NAMES[MARGARET]]


def test_before_the_group_opens_only_a_solo_session_calls(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    keep_record(store, ADA, "validated", {"C1.b": "redo"})
    eval_ = start_eval(make_client, test_settings, store, Clock(ON_THE_DAY))
    assert answer(started(eval_, ADA), 1).status_code == 200
    propose(store, ADA, "C1", 1, point="C1.b", **BELOW)

    assert to_call(eval_) == [(NAMES[ADA], "below-reading-day", 1)]


def test_before_the_group_opens_nobody_is_to_call(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = start_eval(make_client, test_settings, store, Clock())

    assert call_list(eval_) == {"at_the_desk": [], "to_call": []}
