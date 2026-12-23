import json
import re
from datetime import timedelta

import pytest
from conftest import MakeClient, store_on
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import keep_record
from eval_path_helpers import ADA, ROSTER, Clock, post_sets
from fake_github import FakeGitHub
from machine_helpers import keyed, on_the_day, texts
from proposal_helpers import LEVELS, READING_DAY, Links, Reads

from app.link_content import LinkContent
from app.settings import Settings
from app.store import InMemoryStore

ALAN = 1041
MARGARET = 1011
LINK = "https://github.com/a-student/lendly/pull/4"
PROOF = "Lendly counts the loans it keeps at once, and its test shows where."


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def test_a_batch_holds_its_id_the_instructions_and_the_answers_as_they_were_sent(
    make_client: MakeClient, test_settings: Settings
) -> None:
    day = on_the_day(make_client, keyed(test_settings), Clock())
    day.send(ADA, "Twice as many.")
    day.send(ALAN, "", dont_know=True)
    day.send(ADA, "In my README.", link=LINK)

    batch = day.machine.take()

    assert batch.keys() == {"id", "instructions", "document"}
    assert isinstance(batch["instructions"], str) and batch["instructions"].strip()
    document = batch["document"]
    assert document["levels"] == LEVELS
    assert document["verdicts"] == ["yes", "not-yet"]
    assert [
        (sent["id"], sent["student"], sent["answer"], sent["dont_know"], sent["link"])
        for sent in document["answers"]
    ] == [
        ("A1", "S1", "Twice as many.", False, None),
        ("A2", "S2", "", True, None),
        ("A3", "S1", "In my README.", False, LINK),
    ]
    assert document["answers"][0]["expectation"].keys() == set(LEVELS)


def test_a_batch_holds_no_name_login_id_or_reading_day_level(
    make_client: MakeClient, test_settings: Settings
) -> None:
    documents = []
    for level in (None, *LEVELS):
        clock = Clock()
        store = InMemoryStore(clock=clock)
        post_sets(store)
        if level is not None:
            keep_record(store, ADA, "validated", {"C1.b": level, "C1.a": level})
        day = on_the_day(make_client, keyed(test_settings), clock, store)
        for github_id in (ADA, ALAN, MARGARET):
            day.send(github_id, "Twice as many.", "In my README.", link=LINK)
        batch = day.machine.take()
        documents.append(batch["document"])
        whole = json.dumps(batch, ensure_ascii=False)
        for student in ROSTER:
            assert student.name not in whole
            assert student.github_login not in whole
            assert not re.search(rf"\b{student.github_id}\b", whole)

    assert len(documents[0]["answers"]) == 6
    assert all(document == documents[0] for document in documents)


def test_a_batch_stops_at_the_token_budget_and_the_next_one_goes_on(
    make_client: MakeClient, test_settings: Settings
) -> None:
    settings = keyed(test_settings, proposer_token_budget_per_call=200)
    day = on_the_day(make_client, settings, Clock())
    day.send(ADA, "First. " * 50, "Second. " * 50, "Third.")

    batches = [day.machine.take() for _ in range(2)]

    assert [texts(batch) for batch in batches] == [
        ["First. " * 50],
        ["Second. " * 50],
    ]


@pytest.mark.parametrize("read_after", [12, None])
def test_an_answer_is_lent_once_its_link_is_read_or_30_seconds_have_passed(
    make_client: MakeClient, test_settings: Settings, read_after: int | None
) -> None:
    clock, reads = Clock(), Reads(at_once=False)
    links = Links({LINK: LinkContent(PROOF, READING_DAY - timedelta(days=3))})
    day = on_the_day(make_client, keyed(test_settings), clock, links=links, reads=reads)
    day.send(ADA, "Twice as many.", "In my README.", link=LINK)
    [alone] = [day.machine.take()]
    day.pass_time(read_after or 28)
    assert day.machine.has_nothing_to_read()

    if read_after:
        reads.finish()
    day.pass_time(1)

    assert texts(alone) == ["Twice as many."]
    [sent] = day.machine.take()["document"]["answers"]
    assert sent["answer"] == "In my README."
    assert sent["link_content"] == (PROOF if read_after else None)


def test_100_empty_polls_make_no_request_to_github(
    make_client: MakeClient, test_settings: Settings
) -> None:
    github = FakeGitHub()
    store = store_on(github)
    post_sets(store)
    day = on_the_day(make_client, keyed(test_settings), Clock(), store)
    day.send(ADA, "Twice as many.")
    day.machine.take()
    before = (github.reads, github.write_requests)

    polled = [day.machine.ask().status_code for _ in range(100)]

    assert polled == [204] * 100
    assert (github.reads, github.write_requests) == before
