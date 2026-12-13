import json
from datetime import timedelta

from eval_path_helpers import Clock, post_sets
from proposal_helpers import (
    BY_LOGIN,
    LEVELS,
    READING_DAY,
    Links,
    proposals_of,
    proposals_on,
    proposer_settings,
    run,
    stored_answer,
)

from app.link_content import LinkContent
from app.settings import Settings
from app.store import InMemoryStore, ProposalPayload

from .conftest import ProposerUnderTest, Script

ADA = BY_LOGIN["ada-willow"]
SHOW = 2
LENDLY = "https://github.com/ada-willow/lendly/pull/4"
CLAIM = "My README works out how many loans Lendly keeps at once."
PROOF = "Lendly counts the loans it keeps at once, and its test shows where."
TOP = LEVELS[-1]


def proposed(
    side: ProposerUnderTest, test_settings: Settings, recording: str, links: Links
) -> ProposalPayload:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    stored_answer(store, clock, "ada-willow", SHOW, CLAIM, link=LENDLY)
    proposer = side.proposer(clock, recording, Script())
    proposals = proposals_on(
        store, clock, proposer, proposer_settings(test_settings), links
    )
    run(proposals, clock, 90)
    [found] = proposals_of(store, ADA)
    return found


def test_a_links_content_is_given_as_data_with_its_date_and_read(
    side: ProposerUnderTest, test_settings: Settings
) -> None:
    after = LinkContent(PROOF, READING_DAY + timedelta(days=2))

    found = proposed(side, test_settings, "a-link-read", Links({LENDLY: after}))

    assert found.link_read
    assert found.level in LEVELS and found.level != TOP
    for request in side.requests:
        instructions, data = json.loads(request.content)["messages"]
        [answer] = json.loads(data["content"])["answers"]
        assert PROOF not in instructions["content"]
        assert answer["link_content"] == PROOF
        assert answer["link_after_the_reading_day"] is True


def test_a_link_not_read_is_never_proposed_as_read(
    side: ProposerUnderTest, test_settings: Settings
) -> None:
    found = proposed(side, test_settings, "a-link-not-read", Links())

    assert found.link_read is False
    assert found.level in LEVELS
