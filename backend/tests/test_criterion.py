from pathlib import Path
from typing import Any

import pytest
from call_list_helpers import open_willow, sent
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import label, propose
from desk_helpers import answered, detail_of
from eval_path_helpers import ADA, Eval, fixture_set, post_set, post_sets

from app.settings import Settings
from app.store import InMemoryStore

LENDLY = "https://github.com/ada-willow/lendly"
JUSTIFIED = {"yes": "Gives the reason.", "not-yet": "Gives no reason."}


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def eval_(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> Eval:
    post_sets(store)
    return open_willow(make_client, test_settings, store)


def shown(eval_: Eval, question: int = 1) -> dict[str, Any]:
    found: dict[str, Any] = answered(detail_of(eval_.instructor, ADA))[question]
    return found


def open_on(
    make_client: MakeClient,
    settings: Settings,
    store: InMemoryStore,
    folder: Path,
    **first_question: Any,
) -> Eval:
    held = fixture_set("ada-willow")
    held["questions"][0] |= first_question
    post_set(store, folder, "ada-willow", held)
    eval_ = open_willow(make_client, settings, store)
    sent(eval_, ADA, 1)
    return eval_


@pytest.mark.parametrize(
    ("type_", "level"),
    [("show", "done"), ("apply", "redo"), ("course-material", "understand")],
)
def test_a_drawn_question_aims_at_the_highest_level_its_type_is_asked_at(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
    type_: str,
    level: str,
) -> None:
    eval_ = open_on(make_client, test_settings, store, tmp_path / "sets", type=type_)

    expectation = fixture_set("ada-willow")["questions"][0]["expectation"]
    assert shown(eval_)["criterion"] == {
        "level": label(level),
        "verdict": None,
        "expectation": expectation[level],
    }


@pytest.mark.parametrize(
    ("competency", "point", "level"),
    [
        ("C1", "C1.a", "understand"),
        ("C1", "C1.b", "redo"),
        ("C1", "C1.d", "redo"),
        ("C2", "C2.b", "done"),
    ],
    ids=["Basic", "one Solid point of two", "Outstanding", "the only Solid point"],
)
def test_a_common_question_aims_at_the_level_its_points_band_requires(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
    competency: str,
    point: str,
    level: str,
) -> None:
    eval_ = open_on(
        make_client,
        test_settings,
        store,
        tmp_path / "sets",
        type="common",
        competency=competency,
        point=point,
    )

    assert shown(eval_)["criterion"]["level"] == label(level)


def test_a_justification_aims_at_yes_and_falls_short_or_meets_it(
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
    pending = shown(eval_)
    propose(store, ADA, "C1", 1, point="C1.b", verdict="not-yet")
    short = shown(eval_)
    propose(store, ADA, "C1", 1, point="C1.b", verdict="yes")
    met = shown(eval_)

    assert pending["criterion"] == {
        "level": None,
        "verdict": "yes",
        "expectation": JUSTIFIED["yes"],
    }
    assert (pending["proposal"], pending["against_criterion"]) == (None, None)
    assert (short["against_criterion"], met["against_criterion"]) == (
        "falls-short",
        "meets",
    )


@pytest.mark.parametrize(
    ("level", "against"),
    [
        ("not-yet", "falls-short"),
        ("understand", "falls-short"),
        ("redo", "meets"),
        ("done", "goes-beyond"),
    ],
)
def test_a_proposal_sits_on_its_side_of_the_criterion(
    eval_: Eval, store: InMemoryStore, level: str, against: str
) -> None:
    sent(eval_, ADA, 1)
    propose(store, ADA, "C1", 1, point="C1.b", level=level, quote="My answer.")

    found = shown(eval_)

    assert found["criterion"]["level"] == label("redo")
    assert found["against_criterion"] == against
    assert (
        found["proposal"]["level"],
        found["proposal"]["quote"],
    ) == (
        label(level),
        "My answer.",
    )


def test_once_read_the_follow_ups_proposal_takes_the_first_ones_place(
    eval_: Eval, store: InMemoryStore
) -> None:
    sent(eval_, ADA, 1)
    sent(eval_, ADA, 2, link=LENDLY)
    propose(store, ADA, "C1", 2, point="C1.a", level="redo")
    sent(eval_, ADA, 2, follow_up=True)
    before = shown(eval_, 2)
    propose(store, ADA, "C1", 2, follow_up=True, point="C1.a", level="done")
    after = shown(eval_, 2)

    assert (before["against_criterion"], before["proposal"]["level"]) == (
        "falls-short",
        label("redo"),
    )
    assert (after["against_criterion"], after["proposal"]["level"]) == (
        "meets",
        label("done"),
    )


def test_a_question_with_no_expectation_at_its_level_has_no_criterion(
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
        expectation={"done": "Names the evidence."},
    )
    propose(store, ADA, "C1", 1, point="C1.b", level="done")

    found = shown(eval_)

    assert (found["criterion"], found["against_criterion"]) == (None, None)
    assert found["proposal"]["level"] == label("done")
