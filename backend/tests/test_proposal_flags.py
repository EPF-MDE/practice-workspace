import json
from pathlib import Path
from typing import Any

import pytest
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import Clock, post_sets
from proposal_helpers import (
    BY_LOGIN,
    LEVELS,
    Recording,
    proposals_of,
    proposals_on,
    run,
    stored_answer,
)

from app.settings import Settings
from app.store import InMemoryStore

FICTIONAL_ANSWERS = (
    Path(__file__).parent / "fixtures" / "eval-sessions" / "fictional-answers.json"
)
STRONG = "My project names the evidence, and the test shows where it holds."
NEAR_THE_TOP = (
    "It applies to my Evidence Project: it names the evidence and shows it in the "
    "service."
)


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def fictional_session() -> dict[str, list[dict[str, Any]]]:
    loaded: dict[str, list[dict[str, Any]]] = json.loads(
        FICTIONAL_ANSWERS.read_text(encoding="utf-8")
    )
    return loaded


def proposed(settings: Settings, *answers: tuple[str, int, str, int]) -> InMemoryStore:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    for login, question, text, defocus in answers:
        stored_answer(store, clock, login, question, text, defocus_seconds=defocus)
    run(proposals_on(store, clock, Recording(clock), settings), clock, 30 * 60)
    return store


def test_the_default_thresholds_raise_about_one_flag_per_student_on_a_session(
    test_settings: Settings,
) -> None:
    session = fictional_session()
    store = proposed(
        test_settings,
        *(
            (login, a["question"], a["text"], a.get("defocus_seconds", 0))
            for login, answers in session.items()
            for a in answers
        ),
    )

    flags = {
        login: sum(
            p.borderline + p.strong_after_defocus
            for p in proposals_of(store, BY_LOGIN[login])
        )
        for login in session
    }
    assert all(
        len(proposals_of(store, BY_LOGIN[login])) == len(answers)
        for login, answers in session.items()
    )
    assert 0 < sum(flags.values()) <= len(session)
    assert max(flags.values()) <= 2


def test_a_strong_answer_is_flagged_after_a_defocus_longer_than_the_threshold(
    test_settings: Settings,
) -> None:
    store = proposed(
        test_settings,
        ("ada-willow", 2, STRONG, 121),
        ("ada-willow", 3, STRONG, 120),
        ("ada-willow", 5, "It is the number.", 600),
    )

    found = {p.question: p for p in proposals_of(store, BY_LOGIN["ada-willow"])}
    assert [found[n].strong_after_defocus for n in (2, 3, 5)] == [True, False, False]


def test_the_flag_thresholds_are_instance_settings(test_settings: Settings) -> None:
    answers = (("ada-willow", 2, STRONG, 200), ("ada-willow", 3, NEAR_THE_TOP, 0))
    by_default = proposed(test_settings, *answers)
    tuned = proposed(
        test_settings.model_copy(
            update={
                "proposal_long_defocus_seconds": 300,
                "proposal_borderline_below": 0.1,
            }
        ),
        *answers,
    )

    def flags(store: InMemoryStore) -> list[tuple[bool, bool]]:
        return [
            (p.strong_after_defocus, p.borderline)
            for p in proposals_of(store, BY_LOGIN["ada-willow"])
        ]

    assert flags(by_default) == [(True, False), (False, True)]
    assert flags(tuned) == [(False, False), (False, False)]


def test_a_declared_use_of_help_or_a_defocus_never_lowers_the_proposed_level(
    test_settings: Settings,
) -> None:
    alone = "The course material explains it from the habits of the readers."
    helped = f"I asked an AI to check my wording. {alone}"
    store = proposed(
        test_settings,
        ("ada-willow", 3, alone, 0),
        ("alan-willow", 3, helped, 0),
        ("margaret-willow", 3, alone, 900),
        ("ada-willow", 2, STRONG, 0),
        ("alan-willow", 2, f"{STRONG} A friend helped me find the line.", 0),
        ("margaret-willow", 2, STRONG, 900),
    )

    levels = {
        (login, p.question): p.level
        for login in ("ada-willow", "alan-willow", "margaret-willow")
        for p in proposals_of(store, BY_LOGIN[login])
    }
    assert {
        levels[(login, 3)] for login in ("ada-willow", "alan-willow", "margaret-willow")
    } == {"understand"}
    assert {
        levels[(login, 2)] for login in ("ada-willow", "alan-willow", "margaret-willow")
    } == {LEVELS[-1]}
