from collections.abc import Sequence
from datetime import timedelta

import httpx
import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import ADA, Clock, answer, post_sets, screen, start_eval
from proposal_helpers import (
    BY_LOGIN,
    LEVELS,
    READING_DAY,
    Links,
    Reads,
    Timed,
    proposals_of,
    proposals_on,
    proposer_settings,
    run,
    stored_answer,
)

from app.link_content import HostedLinkReader, LinkContent
from app.proposals import FakeProposer, Proposals
from app.repository_reading import HttpGitHub, static_token
from app.settings import Settings
from app.store import InMemoryStore, ProposalPayload

ADA_OF_WILLOW = BY_LOGIN["ada-willow"]
SHOW, COMMON, COURSE_MATERIAL, APPLY = 2, 1, 3, 5
TOP, BELOW_THE_TOP, LOWEST = LEVELS[-1], LEVELS[-2], LEVELS[0]
CLAIM = "I did it all."
LENDLY = "https://github.com/ada-willow/lendly/blob/main/README.md"
PROOF = LinkContent(
    "Lendly names the evidence of each loan, and where it shows: in its tests.",
    READING_DAY - timedelta(days=3),
)


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def proposed(
    settings: Settings,
    links: Links | HostedLinkReader,
    sent: Sequence[tuple[int, bool, str | None]],
    reads: Reads | None = None,
    seconds: int = 90,
) -> tuple[InMemoryStore, Clock, Timed, Reads]:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    for question, follow_up, link in sent:
        stored_answer(
            store, clock, "ada-willow", question, CLAIM, follow_up=follow_up, link=link
        )
    proposer = Timed(FakeProposer(LEVELS), clock)
    reads = reads or Reads()
    proposals = proposals_on(
        store, clock, proposer, proposer_settings(settings), links, reads
    )
    run(proposals, clock, seconds)
    return store, clock, proposer, reads


def only(store: InMemoryStore) -> ProposalPayload:
    [found] = proposals_of(store, ADA_OF_WILLOW)
    return found


def test_a_show_answers_link_is_read_and_its_proof_judged_not_the_claim(
    test_settings: Settings,
) -> None:
    store, _, proposer, _ = proposed(
        test_settings, Links({LENDLY: PROOF}), [(SHOW, False, LENDLY)]
    )

    [item] = proposer.calls[0].batch
    assert item.link_content == PROOF.text
    found = only(store)
    assert (found.level, found.link_read) == (TOP, True)


@pytest.mark.parametrize(
    "links",
    [Links(), Links({LENDLY: PROOF}, failing={LENDLY})],
    ids=["unreadable", "failing"],
)
def test_a_link_not_read_gets_a_proposal_saying_so_on_the_text_alone(
    test_settings: Settings, links: Links
) -> None:
    store, _, proposer, _ = proposed(test_settings, links, [(SHOW, False, LENDLY)])

    [item] = proposer.calls[0].batch
    assert item.link_content is None
    found = only(store)
    assert (found.level, found.link_read) == (LOWEST, False)


def test_only_a_show_or_apply_answers_link_or_a_follow_ups_is_read(
    test_settings: Settings,
) -> None:
    links = Links()
    sent = [
        (COMMON, False, f"{LENDLY}?common"),
        (SHOW, False, f"{LENDLY}?show"),
        (SHOW, True, f"{LENDLY}?follow-up"),
        (COURSE_MATERIAL, False, f"{LENDLY}?course-material"),
        (APPLY, False, f"{LENDLY}?apply"),
    ]

    store, *_ = proposed(test_settings, links, sent)

    assert links.asked == [f"{LENDLY}?{w}" for w in ("show", "follow-up", "apply")]
    assert len(proposals_of(store, ADA_OF_WILLOW)) == len(sent)


def slow(settings: Settings) -> tuple[InMemoryStore, Proposals, Reads, Clock]:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    stored_answer(store, clock, "ada-willow", SHOW, CLAIM, link=LENDLY)
    stored_answer(store, clock, "ada-willow", COURSE_MATERIAL, CLAIM)
    reads = Reads(at_once=False)
    proposals = proposals_on(
        store,
        clock,
        FakeProposer(LEVELS),
        proposer_settings(settings),
        Links({LENDLY: PROOF}),
        reads,
    )
    return store, proposals, reads, clock


def test_a_slow_read_delays_no_other_answer_and_is_proposed_once_it_ends(
    test_settings: Settings,
) -> None:
    store, proposals, reads, clock = slow(test_settings)

    run(proposals, clock, 20)
    before = [p.question for p in proposals_of(store, ADA_OF_WILLOW)]
    reads.finish()
    run(proposals, clock, 90)

    assert before == [COURSE_MATERIAL]
    [late] = [p for p in proposals_of(store, ADA_OF_WILLOW) if p.question == SHOW]
    assert late.link_read


def test_a_read_that_never_ends_leaves_its_link_not_read_and_its_answer_proposed(
    test_settings: Settings,
) -> None:
    store, proposals, reads, clock = slow(test_settings)

    run(proposals, clock, 90)
    reads.finish()
    run(proposals, clock, 90)

    [shown] = [p for p in proposals_of(store, ADA_OF_WILLOW) if p.question == SHOW]
    assert not shown.link_read


@pytest.mark.parametrize(
    ("days_after_the_reading_day", "level"),
    [(-1, TOP), (1, BELOW_THE_TOP)],
)
def test_work_dated_after_the_reading_day_is_given_as_such_and_not_worth_the_top(
    test_settings: Settings, days_after_the_reading_day: int, level: str
) -> None:
    content = LinkContent(
        PROOF.text, READING_DAY + timedelta(days=days_after_the_reading_day)
    )

    store, _, proposer, _ = proposed(
        test_settings, Links({LENDLY: content}), [(SHOW, False, LENDLY)]
    )

    [item] = proposer.calls[0].batch
    assert item.link_after_the_reading_day == (days_after_the_reading_day > 0)
    assert only(store).level == level


@pytest.mark.parametrize(
    "link",
    [
        "https://drive.example/folder",
        "https://github.com.drive.example/ada-willow/lendly",
        "https://raw.githubusercontent.com/ada-willow/lendly/main/README.md",
    ],
)
def test_a_link_outside_github_and_gitlab_is_never_opened(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch, link: str
) -> None:
    requested: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(404)

    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda _, request: record(request)
    )
    links = HostedLinkReader(lambda: HttpGitHub(static_token("fictional-token")))

    store, *_ = proposed(test_settings, links, [(SHOW, False, link)])

    assert requested == []
    assert only(store).link_read is False


def test_a_student_sends_a_linked_answer_before_its_link_is_read(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    links, reads = Links({LENDLY: PROOF}), Reads(at_once=False)
    proposals = proposals_on(
        store,
        clock,
        FakeProposer(LEVELS),
        proposer_settings(test_settings),
        links,
        reads,
    )
    eval_ = start_eval(make_client, test_settings, store, clock, proposals)
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    ada.get("/api/eval/session")

    sent = []
    for number in (COMMON, SHOW):
        screen(ada)
        sent.append(answer(ada, number, text=CLAIM, link=LENDLY).status_code)

    assert sent == [200, 200]
    assert links.asked == []
    reads.finish()
    assert links.asked == [LENDLY]
