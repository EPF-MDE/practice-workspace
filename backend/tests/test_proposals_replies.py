import json
import logging
from pathlib import Path
from typing import Any

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import label
from eval_path_helpers import ADA, Clock, fixture_set, post_set
from machine_helpers import (
    LOWEST,
    SUMMARY,
    TOP,
    OnTheDay,
    a_reply,
    keyed,
    on_the_day,
    texts,
)

from app.settings import Settings


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def day(make_client: MakeClient, test_settings: Settings) -> OnTheDay:
    day = on_the_day(make_client, keyed(test_settings), Clock())
    day.send(ADA, "Twice as many.", "In my README.", "Habits change.")
    return day


def test_a_reply_puts_each_answers_level_quote_and_summary_on_the_dashboard(
    day: OnTheDay,
) -> None:
    batch = day.machine.take()

    kept = day.machine.reply(
        batch, A1={"quote": "Twice as"}, A2={"level": LOWEST, "certainty": 0.1}
    )
    day.pass_time(60)

    assert kept == 3
    assert day.machine.has_nothing_to_read()
    assert [day.point("ada-willow", n)["level"] for n in (1, 2, 3)] == [
        label(TOP),
        label(LOWEST),
        label(TOP),
    ]
    first, second = (day.proposal(ADA, n) for n in (1, 2))
    assert first is not None and second is not None
    assert (first["quote"], first["summary"]) == ("Twice as", SUMMARY)
    assert (first["borderline"], second["borderline"]) == (False, True)


def test_a_reply_in_a_code_fence_is_read(day: OnTheDay) -> None:
    batch = day.machine.take()

    fenced = f"```json\n{a_reply(batch['document'])}\n```"

    assert day.machine.hand_back(batch["id"], fenced).json() == {"kept": 3}


@pytest.mark.parametrize(
    "refused",
    [
        {"level": "excellent"},
        {"level": "Solid"},
        {"level": None, "verdict": "yes"},
        {"level": None},
        {"answer": "A9"},
    ],
    ids=["unknown-level", "a-band", "a-verdict", "neither", "unknown-label"],
)
def test_an_answer_with_no_valid_proposal_is_lent_again_and_its_neighbours_are_kept(
    day: OnTheDay, refused: dict[str, Any]
) -> None:
    kept = day.machine.reply(day.machine.take(), A2=refused)
    day.pass_time(60)

    assert kept == 2
    assert [day.point("ada-willow", n)["pending"] for n in (1, 2, 3)] == [
        False,
        True,
        False,
    ]
    assert texts(day.machine.take()) == ["In my README."]


def test_an_answer_or_a_summary_left_out_of_the_reply_is_lent_again(
    day: OnTheDay,
) -> None:
    batch = day.machine.take()
    reply = json.loads(a_reply(batch["document"]))
    without_an_answer = {**reply, "proposals": reply["proposals"][1:]}
    without_a_summary = {**reply, "summaries": []}

    kept = day.machine.hand_back(batch["id"], json.dumps(without_an_answer)).json()
    again = day.machine.take()
    none = day.machine.hand_back(again["id"], json.dumps(without_a_summary)).json()

    assert (kept, none) == ({"kept": 2}, {"kept": 0})
    assert texts(again) == texts(day.machine.take()) == ["Twice as many."]


@pytest.mark.parametrize(
    "text", ["", "I will not judge these answers.", "{}", "[]", "null", "\ud800"]
)
def test_an_unreadable_reply_keeps_nothing_and_its_answers_are_lent_again(
    day: OnTheDay, text: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    batch = day.machine.take()

    response = day.machine.hand_back(batch["id"], text.encode("utf-8", "surrogatepass"))

    assert (response.status_code, response.json()) == (200, {"kept": 0})
    assert texts(day.machine.take()) == texts(batch)
    assert "I will not judge" not in caplog.text


def test_an_invented_quote_is_dropped_and_its_level_kept(day: OnTheDay) -> None:
    kept = day.machine.reply(day.machine.take(), A1={"quote": "twice as many"})
    day.pass_time(10)

    found = day.proposal(ADA, 1)
    assert kept == 3
    assert found is not None
    assert (found["quote"], found["level"]) == (None, label(TOP))


def test_a_justification_question_takes_a_verdict_and_refuses_a_level(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    justified = fixture_set("ada-willow")
    justified["questions"][0] |= {
        "type": "justification",
        "expectation": {"yes": "Justifies the Basic point."},
    }
    day = on_the_day(
        make_client,
        keyed(test_settings),
        Clock(),
        post=lambda store: post_set(store, tmp_path, "ada-willow", justified),
    )
    day.send(ADA, "It holds.")

    refused = day.machine.reply(day.machine.take(), A1={"level": TOP, "verdict": None})
    kept = day.machine.reply(day.machine.take(), A1={"verdict": "not-yet"})
    day.pass_time(10)

    assert (refused, kept) == (0, 1)
    point = day.point("ada-willow", 1)
    assert (point["verdict"], point["level"]) == ("not-yet", None)
