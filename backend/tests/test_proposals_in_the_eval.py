import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import (
    ADA,
    Clock,
    Eval,
    answer,
    choose,
    post_sets,
    screen,
    start_eval,
)
from fastapi.testclient import TestClient
from proposal_helpers import (
    BY_LOGIN,
    Recording,
    proposals_of,
    proposals_on,
    proposer_settings,
    run,
)

from app.proposals import Proposals
from app.settings import Settings
from app.store import InMemoryStore

ADA_OF_WILLOW = BY_LOGIN["ada-willow"]
TEXT = "My project names the evidence, and the test shows where it holds."
LINK = "https://github.com/ada-willow/lendly"
QUESTIONS = list(range(1, 10))
FOLLOWED_UP = [2, 8]
CHANGED_CONSTRAINT = 10
ANSWERS = len(QUESTIONS) + len(FOLLOWED_UP) + 1


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def started(
    make_client: MakeClient,
    settings: Settings,
    store: InMemoryStore,
    clock: Clock,
    proposer: Recording,
) -> tuple[Eval, Proposals]:
    proposals = proposals_on(store, clock, proposer, proposer_settings(settings))
    eval_ = start_eval(make_client, settings, store, clock, proposals)
    eval_.change("Willow", "open")
    return eval_, proposals


def walk(
    eval_: Eval, student: TestClient, proposals: Proposals, clock: Clock
) -> list[str]:
    responses = [student.get("/api/eval/session").text]
    current = screen(student)
    while current["screen"] != "end":
        if current["screen"] == "break-next":
            eval_.change("Willow", "pause")
            eval_.change("Willow", "resume")
        responses.append(student.get("/api/eval/question").text)
        current = screen(student)
        run(proposals, clock, 45)
        if current["screen"] == "changed-constraint-or-finish":
            sent = choose(student, "changed-constraint")
        else:
            question = current["question"]
            sent = answer(
                student,
                question["number"],
                follow_up=question["asked"] == "follow-up",
                text=TEXT,
                link=LINK,
            )
        assert sent.status_code == 200, sent.text
        responses.append(sent.text)
        current = sent.json()
    return [r.replace(str(clock.now.year), "") for r in responses]


def test_with_the_proposer_failing_all_along_a_student_sees_no_change(
    make_client: MakeClient, test_settings: Settings
) -> None:
    seen = []
    for failing in (0, 10_000):
        clock = Clock()
        store = InMemoryStore(clock=clock)
        post_sets(store)
        eval_, proposals = started(
            make_client, test_settings, store, clock, Recording(clock, failing)
        )
        seen.append(walk(eval_, eval_.student(ADA), proposals, clock))
        run(proposals, clock, 600)
        assert bool(proposals_of(store, ADA_OF_WILLOW)) == (failing == 0)

    assert seen[0] == seen[1]


def test_no_student_response_mentions_a_proposal(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    eval_, proposals = started(
        make_client, test_settings, store, clock, Recording(clock)
    )
    ada = eval_.student(ADA)

    responses = walk(eval_, ada, proposals, clock)
    run(proposals, clock, 600)
    responses += [ada.get("/api/eval/question").text, ada.get("/api/eval/session").text]

    found = proposals_of(store, ADA_OF_WILLOW)
    assert found
    told = {p.summary for p in found} | {p.quote for p in found if p.quote}
    for response in responses:
        assert "proposal" not in response.lower()
        assert not any(text in response for text in told)


def test_an_eval_makes_two_writes_per_answer_and_none_for_polling(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    eval_, proposals = started(
        make_client, test_settings, store, clock, Recording(clock)
    )
    ada = eval_.student(ADA)
    before = store.writes

    walk(eval_, ada, proposals, clock)
    for _ in range(30):
        ada.get("/api/eval/question")
        ada.get("/api/eval/session")
        eval_.instructor.get("/api/instructor/groups")
    run(proposals, clock, 600)

    answers = len(proposals_of(store, ADA_OF_WILLOW))
    assert answers == ANSWERS
    assert store.writes - before == 2 * answers


def test_a_follow_up_and_the_changed_constraint_each_get_a_proposal_of_their_own(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    eval_, proposals = started(
        make_client, test_settings, store, clock, Recording(clock)
    )

    walk(eval_, eval_.student(ADA), proposals, clock)
    run(proposals, clock, 600)

    found = proposals_of(store, ADA_OF_WILLOW)
    assert [p.question for p in found if p.follow_up] == FOLLOWED_UP
    assert [p.question for p in found if not p.follow_up] == [
        *QUESTIONS,
        CHANGED_CONSTRAINT,
    ]
    assert [p.question for p in found if p.verdict is not None] == [CHANGED_CONSTRAINT]
    assert [p.question for p in found if p.level is None] == [CHANGED_CONSTRAINT]


def test_after_a_restart_stored_answers_without_a_proposal_are_queued_again(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    eval_, proposals = started(
        make_client, test_settings, store, clock, Recording(clock, failing=10_000)
    )
    walk(eval_, eval_.student(ADA), proposals, clock)
    assert proposals_of(store, ADA_OF_WILLOW) == []

    after_the_restart = proposals_on(
        store, clock, Recording(clock), proposer_settings(test_settings)
    )
    run(after_the_restart, clock, 600)

    assert len(proposals_of(store, ADA_OF_WILLOW)) == ANSWERS


def test_once_the_session_is_closed_its_unproposed_answers_are_queued_again(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    eval_, proposals = started(
        make_client, test_settings, store, clock, Recording(clock)
    )
    run(proposals, clock, 1)
    other, others_proposals = started(
        make_client, test_settings, store, clock, Recording(clock, failing=10_000)
    )
    walk(other, other.student(ADA), others_proposals, clock)
    run(proposals, clock, 600)
    assert proposals_of(store, ADA_OF_WILLOW) == []

    assert eval_.change("Willow", "close") == 200
    run(proposals, clock, 600)

    assert len(proposals_of(store, ADA_OF_WILLOW)) == ANSWERS


def test_with_no_proposer_an_eval_writes_its_answers_and_nothing_more(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    proposals = proposals_on(store, clock, None, proposer_settings(test_settings))
    eval_ = start_eval(make_client, test_settings, store, clock, proposals)
    eval_.change("Willow", "open")
    before = store.writes

    walk(eval_, eval_.student(ADA), proposals, clock)
    assert eval_.change("Willow", "close") == 200
    run(proposals, clock, 600)

    assert proposals_of(store, ADA_OF_WILLOW) == []
    assert store.writes - before == ANSWERS


def test_without_an_ai_provider_the_eval_runs_and_its_answers_wait(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    no_provider = test_settings.model_copy(
        update={"sign_in": "github", "repository_reading": "fake"}
    )
    eval_ = start_eval(make_client, no_provider, store, clock)
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)

    sent = answer(ada, screen(ada)["question"]["number"], text=TEXT)

    assert sent.status_code == 200
    assert sent.json()["screen"] == "question"
    assert proposals_of(store, ADA_OF_WILLOW) == []
