from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import timedelta
from itertools import pairwise
from pathlib import Path

import pytest
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import Clock, fixture_set, post_set, post_sets
from proposal_helpers import (
    BY_LOGIN,
    INTERVAL,
    LEVELS,
    Recording,
    proposals_of,
    proposals_on,
    proposer_settings,
    run,
    stored_answer,
)

from app.proposals import AnswerKey, Proposed, ToPropose
from app.settings import Settings
from app.store import InMemoryStore, Verdict


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


ADA = BY_LOGIN["ada-willow"]
GRACE = BY_LOGIN["grace-cedar"]
STRONG = "I name it. Names the evidence and where it shows."


def answered(clock: Clock) -> InMemoryStore:
    store = InMemoryStore(clock=clock)
    post_sets(store)
    return store


def test_every_stored_answer_gets_one_proposal_with_a_level_of_the_scale(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = answered(clock)
    for question in (1, 2, 3):
        stored_answer(store, clock, "ada-willow", question, STRONG)
    proposals = proposals_on(
        store, clock, Recording(clock), proposer_settings(test_settings)
    )

    run(proposals, clock, 60)

    found = proposals_of(store, ADA)
    assert [(p.question, p.follow_up, p.by) for p in found] == [
        (1, False, "AI"),
        (2, False, "AI"),
        (3, False, "AI"),
    ]
    assert {p.level for p in found} == {LEVELS[-1]}
    assert all(p.verdict is None and p.summary.count("\n") in (1, 2) for p in found)


def test_one_call_at_most_every_interval_in_order_of_sending_up_to_the_budget(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = answered(clock)
    proposer = Recording(clock)
    proposals = proposals_on(
        store,
        clock,
        proposer,
        proposer_settings(test_settings, proposer_token_budget_per_call=200),
    )
    proposals.tick()
    sent = []
    for second in range(40):
        login = "ada-willow" if second % 2 else "grace-cedar"
        question = second // 2 + 1
        if question <= 9:
            sent.append(AnswerKey(BY_LOGIN[login].github_id, 1, question, False))
            stored_answer(store, clock, login, question, STRONG)
    proposals.queue_unproposed([ADA, GRACE])

    run(proposals, clock, 20 * INTERVAL)

    gaps = [b.at - a.at for a, b in pairwise(proposer.calls)]
    assert len(proposer.calls) > 2
    assert all(gap >= timedelta(seconds=INTERVAL) for gap in gaps)
    assert all(
        len(c.batch) == 1 or sum(item.tokens for item in c.batch) <= 200
        for c in proposer.calls
    )
    assert [item.key for c in proposer.calls for item in c.batch] == sent
    assert len(proposals_of(store, ADA)) + len(proposals_of(store, GRACE)) == 18


def test_an_answer_missing_or_whose_call_failed_goes_back_to_the_head(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = answered(clock)
    for question in (1, 2, 3):
        stored_answer(store, clock, "ada-willow", question, STRONG)
    first = AnswerKey(ADA.github_id, 1, 1, False)
    proposer = Recording(clock, failing=1, dropping={first})
    proposals = proposals_on(store, clock, proposer, proposer_settings(test_settings))
    proposals.tick()
    stored_answer(store, clock, "ada-willow", 4, STRONG)
    proposals.queue_unproposed([ADA])

    run(proposals, clock, 4 * INTERVAL)

    batches = [[item.key.question for item in c.batch] for c in proposer.calls]
    assert batches[0] == [1, 2, 3]
    assert batches[1] == [1, 2, 3, 4]
    assert batches[2] == [1]
    assert sorted(p.question for p in proposals_of(store, ADA)) == [1, 2, 3, 4]


def test_a_call_that_raises_counts_as_no_failure_of_its_answers(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = answered(clock)
    for question in (1, 2):
        stored_answer(store, clock, "ada-willow", question, STRONG)
    proposer = Recording(clock, failing=3)
    proposals = proposals_on(store, clock, proposer, proposer_settings(test_settings))

    run(proposals, clock, 4 * INTERVAL)

    assert [len(call.batch) for call in proposer.calls] == [2, 2, 2, 2]


def test_a_quote_not_found_word_for_word_is_dropped_and_the_proposal_says_so(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = answered(clock)
    stored_answer(store, clock, "ada-willow", 1, STRONG)
    proposals = proposals_on(
        store,
        clock,
        Recording(clock, quoting="names the evidence"),
        proposer_settings(test_settings),
    )
    run(proposals, clock, 20)
    stored_answer(store, clock, "grace-cedar", 1, STRONG)
    kept = proposals_on(
        store,
        clock,
        Recording(clock, quoting="Names the evidence"),
        proposer_settings(test_settings),
    )
    run(kept, clock, 20)

    [dropped] = proposals_of(store, ADA)
    [found] = proposals_of(store, GRACE)
    assert (dropped.quote, dropped.quote_dropped) == (None, True)
    assert (found.quote, found.quote_dropped) == ("Names the evidence", False)


def test_a_follow_up_is_read_against_its_question_with_its_first_answer(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = answered(clock)
    stored_answer(
        store,
        clock,
        "ada-willow",
        2,
        "It names the evidence.",
        link="https://github.com/ada-willow/lendly",
    )
    stored_answer(
        store, clock, "ada-willow", 2, "Where it shows: line 12.", follow_up=True
    )
    proposer = Recording(clock)
    proposals = proposals_on(store, clock, proposer, proposer_settings(test_settings))

    run(proposals, clock, 20)

    follow_up = next(i for c in proposer.calls for i in c.batch if i.key.follow_up)
    assert follow_up.first_answer == "It names the evidence."
    assert follow_up.asked.startswith("In the link you gave in your Self-assessment")
    assert follow_up.question.number == 2
    assert follow_up.question.expectation[LEVELS[-1]]
    found = {p.follow_up: p for p in proposals_of(store, ADA)}
    assert found[False].level == LEVELS[0]
    assert found[True].level == LEVELS[-1]
    assert found[True].quote == "Where it shows: line 12."


def test_a_justification_question_is_proposed_justified_yes_or_not_yet(
    test_settings: Settings, tmp_path: Path
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    justified = fixture_set("grace-cedar")
    justified["questions"][2]["type"] = "justification"
    justified["questions"][2]["expectation"] = {"yes": "Justifies the Basic point."}
    justified_ada = fixture_set("ada-willow")
    justified_ada["questions"][2] |= {
        "type": "justification",
        "expectation": {"yes": "Justifies the Basic point."},
    }
    post_set(store, tmp_path, "grace-cedar", justified)
    stored_answer(store, clock, "grace-cedar", 3, "It justifies the basic point.")
    stored_answer(store, clock, "grace-cedar", 6, "It explains it.")
    post_set(store, tmp_path, "ada-willow", justified_ada)
    stored_answer(store, clock, "ada-willow", 3, "I would change the cache.")
    proposals = proposals_on(
        store, clock, Recording(clock), proposer_settings(test_settings)
    )

    run(proposals, clock, 20)

    found = {p.question: p for p in proposals_of(store, GRACE)}
    [not_yet] = proposals_of(store, ADA)
    assert (found[3].verdict, found[3].level) == (Verdict.YES, None)
    assert found[3].quote == "It justifies the basic point."
    assert (not_yet.verdict, not_yet.level) == (Verdict.NOT_YET, None)
    assert found[6].verdict is None


@dataclass
class ProposingABand:
    proposed: Recording

    def propose(self, batch: Sequence[ToPropose]) -> Proposed:
        found = self.proposed.propose(batch)
        return Proposed(
            [replace(a, level="Solid") for a in found.answers], found.summaries
        )


def test_a_band_is_never_stored_as_a_proposal_and_its_answer_waits_its_turn(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = answered(clock)
    stored_answer(store, clock, "ada-willow", 1, STRONG)
    proposer = Recording(clock)
    proposals = proposals_on(
        store, clock, ProposingABand(proposer), proposer_settings(test_settings)
    )

    run(proposals, clock, 3 * INTERVAL)

    assert proposals_of(store, ADA) == []
    assert len(proposer.calls) == 3
