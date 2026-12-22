from collections.abc import Iterable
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

from app.roster import Repository, Student
from app.settings import Settings
from app.store import (
    EvalAnswerPayload,
    EvalQuestionPayload,
    InMemoryStore,
    ProposalPayload,
    QuestionSetPayload,
    Store,
)

GITHUB_PER_MINUTE = 80
GITHUB_PER_HOUR = 500
PROPOSALS_UP_TO_PER_MINUTE = 60
PROPOSALS_UP_TO_PER_HOUR = 400
PEAK = 50
WILLOW = ("ada-willow", "alan-willow", "margaret-willow")
EVERY_SET = (*WILLOW, "grace-cedar", "katherine-cedar", "mary-cedar")
TEXT = "My project names the evidence, and the test shows where it holds."


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def written_at(store: Store, students: Iterable[Student]) -> list[datetime]:
    return sorted(
        e.at
        for student in students
        for e in store.record(student).entries
        if isinstance(e.payload, EvalAnswerPayload | ProposalPayload)
    )


def most_in_a_window(
    times: list[datetime], window: timedelta, ending: list[datetime] | None = None
) -> int:
    ends = times if ending is None else ending
    return max(sum(1 for t in times if end - window < t <= end) for end in ends)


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
    run(proposals, clock, 30)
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
    assert all(b - a >= timedelta(seconds=3) for a, b in pairwise(proposed))


def test_17_proposals_ready_at_once_are_stored_in_under_a_minute(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    questions = [(login, number) for login in WILLOW for number in range(1, 10)]
    for login, number in questions[:17]:
        stored_answer(store, clock, login, number, TEXT)
    proposer = Recording(clock)
    proposals = proposals_on(store, clock, proposer, proposer_settings(test_settings))

    run(proposals, clock, 300)

    proposed = sorted(
        e.at
        for login in WILLOW
        for e in store.record(BY_LOGIN[login]).all(ProposalPayload)
    )
    assert [len(call.batch) for call in proposer.calls] == [17]
    assert len(proposed) == 17
    assert proposed[-1] - proposed[0] < timedelta(minutes=1)


def test_a_whole_groups_backlog_and_a_peak_of_answers_keep_both_caps(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    group = [
        Student(5000 + n, f"student-{n}", f"Student {n}", "Willow", Repository(""))
        for n in range(20)
    ]
    question_set = QuestionSetPayload.model_validate(fixture_set("ada-willow"))
    for student in group:
        store.send_question_set(student, question_set)
    to_send = [
        (student, question, follow_up)
        for follow_up in (False, True)
        for question in question_set.questions
        for student in group
    ]
    proposer = Recording(clock)
    proposals = proposals_on(
        store,
        clock,
        proposer,
        proposer_settings(test_settings, proposer_token_budget_per_call=1_000_000),
    )

    def send(student: Student, question: EvalQuestionPayload, follow_up: bool) -> None:
        answer = EvalAnswerPayload(
            question_set_version=1,
            question=question.number,
            follow_up=follow_up,
            text=TEXT,
            shown_at=clock(),
            sent_at=clock(),
        )
        entry = store.send_eval_answer(student, question.competency, answer)
        proposals.queue(student, entry)

    for unsent in to_send[:-PEAK]:
        clock.advance(30)
        send(*unsent)
    for unsent in to_send[-PEAK:]:
        clock.advance(1)
        send(*unsent)
        proposals.tick()
    run(proposals, clock, 2 * 3600)

    times = written_at(store, group)
    proposed = [e.at for s in group for e in store.record(s).all(ProposalPayload)]
    assert len(proposer.calls[0].batch) > len(to_send) - PEAK
    assert len(proposed) == len(to_send)
    for window, cap in (
        (timedelta(minutes=1), PROPOSALS_UP_TO_PER_MINUTE),
        (timedelta(hours=1), PROPOSALS_UP_TO_PER_HOUR),
    ):
        assert most_in_a_window(times, window, ending=proposed) == cap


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
            stored_answer(store, clock, login, question["number"], TEXT)
            proposals.queue_unproposed([BY_LOGIN[login]])
            clock.now -= timedelta(milliseconds=500)
            proposals.tick()

    run(proposals, clock, 3600)

    times = written_at(store, [BY_LOGIN[login] for login in EVERY_SET])
    assert len(times) == 2 * 54
    assert most_in_a_window(times, timedelta(minutes=1)) <= GITHUB_PER_MINUTE - 10
    assert most_in_a_window(times, timedelta(hours=1)) <= GITHUB_PER_HOUR - 50
