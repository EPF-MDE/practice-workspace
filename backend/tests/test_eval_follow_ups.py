import json
from typing import Any

import pytest
from conftest import BEFORE_THE_CLOSE, CountedStore, MakeClient, c1_levels, sign_in
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import (
    ADA,
    Clock,
    Eval,
    answer,
    answer_every_question,
    fixture_set,
    post_sets,
    screen,
    start_eval,
)
from proposal_helpers import Recording, proposals_on, proposer_settings, run

from app.settings import Settings
from app.store import InMemoryStore

ADA_LOGIN = "ada-willow"
SHOW = 2
WRITTEN_FROM = "https://github.com/ada-willow/lendly"
ANOTHER_LINK = "https://github.com/ada-willow/lendly/pull/7"


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def the_question(number: int) -> dict[str, Any]:
    question: dict[str, Any] = fixture_set(ADA_LOGIN)["questions"][number - 1]
    return question


def on_question_2(
    make_client: MakeClient, settings: Settings, store: InMemoryStore, clock: Clock
) -> Eval:
    post_sets(store)
    eval_ = start_eval(make_client, settings, store, clock)
    eval_.change("Willow", "open")
    assert answer(eval_.student(ADA), 1).status_code == 200
    return eval_


def self_assessed(
    make_client: MakeClient, store: InMemoryStore, link: str, clock: Clock | None = None
) -> None:
    practising = make_client(store=store, clock=clock)
    sign_in(practising, ADA)
    sent = practising.post(
        "/api/competencies/C1/self-assessment", json=c1_levels(a=("done", link))
    )
    assert sent.status_code == 200, sent.text


def test_a_link_sent_with_a_show_question_brings_its_follow_up_in_the_response(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = on_question_2(make_client, test_settings, store, Clock())
    ada = eval_.student(ADA)
    assert the_question(SHOW)["type"] == "show"
    before = screen(ada)

    sent = answer(ada, SHOW, link=WRITTEN_FROM).json()

    assert the_question(SHOW)["follow_up"] not in json.dumps(before)
    assert the_question(SHOW)["follow_up_fallback"] not in json.dumps(before)
    assert before["question"]["asked"] == "question"
    assert sent["screen"] == "question"
    assert sent["question"]["asked"] == "follow-up"
    assert sent["question"]["wording"] == the_question(SHOW)["follow_up"]
    assert sent["question"]["link"] == WRITTEN_FROM
    assert (sent["question"]["number"], sent["question"]["total"]) == (SHOW, 9)
    assert screen(ada) == sent


def test_another_link_brings_the_follow_ups_fallback_wording_naming_that_link(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = on_question_2(make_client, test_settings, store, Clock())

    sent = answer(eval_.student(ADA), SHOW, link=ANOTHER_LINK).json()["question"]

    assert sent["asked"] == "follow-up"
    assert sent["wording"] == the_question(SHOW)["follow_up_fallback"]
    assert sent["link"] == ANOTHER_LINK


def test_with_no_link_sent_the_self_assessments_link_brings_the_written_follow_up(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    clock = Clock()
    eval_ = on_question_2(make_client, test_settings, store, clock)
    self_assessed(make_client, store, WRITTEN_FROM)

    sent = answer(eval_.student(ADA), SHOW).json()["question"]

    assert sent["asked"] == "follow-up"
    assert sent["wording"] == the_question(SHOW)["follow_up"]
    assert sent["link"] == WRITTEN_FROM


def test_with_no_link_sent_another_self_assessment_link_brings_the_fallback(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = on_question_2(make_client, test_settings, store, Clock())
    self_assessed(make_client, store, ANOTHER_LINK)

    sent = answer(eval_.student(ADA), SHOW).json()["question"]

    assert sent["asked"] == "follow-up"
    assert sent["wording"] == the_question(SHOW)["follow_up_fallback"]
    assert sent["link"] == ANOTHER_LINK


def test_no_follow_up_without_a_link_nor_after_i_dont_know(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    clock = Clock()
    without_a_link = on_question_2(make_client, test_settings, store, clock)
    no_link = answer(without_a_link.student(ADA), SHOW).json()["question"]

    dont_know_store = InMemoryStore()
    dont_know = on_question_2(make_client, test_settings, dont_know_store, clock)
    self_assessed(make_client, dont_know_store, WRITTEN_FROM)
    after_dont_know = answer(
        dont_know.student(ADA), SHOW, text="", dont_know=True
    ).json()["question"]

    assert (no_link["asked"], no_link["number"]) == ("question", SHOW + 1)
    assert (after_dont_know["asked"], after_dont_know["number"]) == (
        "question",
        SHOW + 1,
    )


def test_no_question_but_a_show_question_brings_a_follow_up(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = on_question_2(make_client, test_settings, store, Clock())
    ada = eval_.student(ADA)
    shown, _ = answer_every_question(eval_, ada, link=ANOTHER_LINK)
    asked = [(q["number"], q["asked"]) for q in shown]

    shows = [q["number"] for q in fixture_set(ADA_LOGIN)["questions"]]
    shows = [n for n in shows if the_question(n)["type"] == "show"]
    assert [n for n, a in asked if a == "follow-up"] == shows
    assert len([a for _, a in asked if a == "question"]) == 9 - 1


def test_a_follow_up_is_an_answer_of_its_own_one_write_never_reopened(
    make_client: MakeClient, test_settings: Settings, counted_store: CountedStore
) -> None:
    store, writes = counted_store
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    answer(ada, 1)
    before = writes()

    asked = answer(ada, SHOW, link=WRITTEN_FROM)
    after_the_question = writes()
    answered = answer(ada, SHOW, follow_up=True, text="Line 12 of the README.")
    after_the_follow_up = writes()
    again = answer(ada, SHOW, follow_up=True)
    question_again = answer(ada, SHOW, link=WRITTEN_FROM)

    assert asked.json()["question"]["asked"] == "follow-up"
    assert after_the_question == before + 1
    assert answered.status_code == 200
    assert answered.json()["question"]["number"] == SHOW + 1
    assert after_the_follow_up == after_the_question + 1
    assert (again.status_code, question_again.status_code) == (409, 409)
    assert writes() == after_the_follow_up


def test_the_follow_up_is_not_taken_for_its_question_nor_its_question_for_it(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = on_question_2(make_client, test_settings, store, Clock())
    ada = eval_.student(ADA)

    early = answer(ada, SHOW, follow_up=True)
    answer(ada, SHOW, link=WRITTEN_FROM)
    late = answer(ada, SHOW)

    assert (early.status_code, late.status_code) == (409, 409)
    assert screen(ada)["question"]["asked"] == "follow-up"


def test_after_a_restart_an_unanswered_follow_up_is_asked(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = on_question_2(make_client, test_settings, store, Clock())
    answer(eval_.student(ADA), SHOW, link=ANOTHER_LINK)

    restarted = start_eval(make_client, test_settings, store, Clock())
    restarted.change("Willow", "open")
    resumed = screen(restarted.student(ADA))["question"]

    assert resumed["asked"] == "follow-up"
    assert resumed["wording"] == the_question(SHOW)["follow_up_fallback"]
    assert resumed["link"] == ANOTHER_LINK


@pytest.mark.parametrize(
    ("sent_link", "self_assessment_link"),
    [
        (None, ANOTHER_LINK),
        (None, WRITTEN_FROM),
        (ANOTHER_LINK, WRITTEN_FROM),
        (WRITTEN_FROM, ANOTHER_LINK),
    ],
)
def test_the_proposer_is_given_the_follow_up_wording_the_student_was_shown(
    make_client: MakeClient,
    test_settings: Settings,
    sent_link: str | None,
    self_assessment_link: str,
) -> None:
    clock = Clock(BEFORE_THE_CLOSE)
    store = InMemoryStore(clock=clock)
    post_sets(store)
    proposer = Recording(clock)
    proposals = proposals_on(store, clock, proposer, proposer_settings(test_settings))
    eval_ = start_eval(make_client, test_settings, store, clock, proposals)
    eval_.change("Willow", "open")
    self_assessed(make_client, store, self_assessment_link, clock)
    ada = eval_.student(ADA)
    answer(ada, 1)
    link = {} if sent_link is None else {"link": sent_link}

    shown = answer(ada, SHOW, **link).json()["question"]
    answer(ada, SHOW, follow_up=True, text="Line 12 of the README.")
    run(proposals, clock, 60)

    [given] = [i for c in proposer.calls for i in c.batch if i.key.follow_up]
    assert shown["asked"] == "follow-up"
    assert given.asked == shown["wording"]
