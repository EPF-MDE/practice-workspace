from datetime import datetime, timedelta
from itertools import pairwise

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import Clock, answer, fixture_set, post_sets, screen, start_eval
from proposal_helpers import (
    BY_LOGIN,
    Recording,
    proposals_of,
    proposals_on,
    proposer_settings,
    run,
    stored_answer,
)

from app.settings import Settings
from app.store import EvalAnswerPayload, InMemoryStore, ProposalPayload, Store

GITHUB_PER_MINUTE = 80
GITHUB_PER_HOUR = 500
WILLOW = ("ada-willow", "alan-willow", "margaret-willow")
EVERY_SET = (*WILLOW, "grace-cedar", "katherine-cedar", "mary-cedar")
TEXT = "My project names the evidence, and the test shows where it holds."


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def written_at(store: Store, logins: tuple[str, ...]) -> list[datetime]:
    return sorted(
        e.at
        for login in logins
        for e in store.record(BY_LOGIN[login]).entries
        if isinstance(e.payload, EvalAnswerPayload | ProposalPayload)
    )


def most_in_a_window(times: list[datetime], window: timedelta) -> int:
    return max(sum(1 for t in times if end - window < t <= end) for end in times)


def test_a_whole_groups_proposals_ready_at_once_are_written_at_a_steady_pace(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    proposer = Recording(clock, failing=10_000)
    proposals = proposals_on(store, clock, proposer, proposer_settings(test_settings))
    eval_ = start_eval(make_client, test_settings, store, clock, proposals)
    eval_.change("Willow", "open")
    for login in WILLOW:
        student = eval_.student(BY_LOGIN[login].github_id)
        for _ in range(5):
            sent = answer(student, screen(student)["question"]["number"], text=TEXT)
            assert sent.status_code == 200
            run(proposals, clock, 10)
    proposer.failing = 0
    run(proposals, clock, 60)
    margaret = BY_LOGIN["margaret-willow"]
    waiting = 15 - sum(len(proposals_of(store, BY_LOGIN[s])) for s in WILLOW)

    sent = answer(
        eval_.student(margaret.github_id),
        screen(eval_.student(margaret.github_id))["question"]["number"],
        text=TEXT,
    )
    assert sent.status_code == 200
    assert len(store.record(margaret).all(EvalAnswerPayload)) == 6
    assert waiting > 0
    assert 15 - sum(len(proposals_of(store, BY_LOGIN[s])) for s in WILLOW) > 0
    run(proposals, clock, 600)

    proposed = sorted(
        e.at
        for login in WILLOW
        for e in store.record(BY_LOGIN[login]).all(ProposalPayload)
    )
    assert len(proposed) == 16
    assert all(b - a >= timedelta(seconds=9) for a, b in pairwise(proposed))


def test_proposals_keep_every_write_under_githubs_limits_with_a_margin(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    proposals = proposals_on(
        store, clock, Recording(clock), proposer_settings(test_settings)
    )
    for login in EVERY_SET:
        for question in fixture_set(login)["questions"]:
            proposals.queue(
                BY_LOGIN[login],
                stored_answer(store, clock, login, question["number"], TEXT),
            )
            clock.now -= timedelta(milliseconds=500)
            proposals.tick()

    run(proposals, clock, 3600)

    times = written_at(store, EVERY_SET)
    assert len(times) == 2 * 60
    assert most_in_a_window(times, timedelta(minutes=1)) <= GITHUB_PER_MINUTE - 10
    assert most_in_a_window(times, timedelta(hours=1)) <= GITHUB_PER_HOUR - 50
