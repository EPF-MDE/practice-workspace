import json
from typing import Any

import pytest
from conftest import CountedStore, MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from ending_helpers import (
    answer_in_turn,
    answered_questions,
    ending,
    send_can_do,
)
from eval_path_helpers import (
    ADA,
    Clock,
    Eval,
    answer_every_question,
    fixture_set,
    post_sets,
    start_eval,
)
from fastapi.testclient import TestClient
from proposal_helpers import BY_LOGIN, Recording, proposals_of, proposals_on, run

from app.settings import Settings
from app.store import InMemoryStore, Store

ALAN = 1041
LINK = "https://github.com/ada-willow/lendly/pull/7"
DONT_KNOW: dict[str, Any] = {"text": "", "dont_know": True}


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def opened(make_client: MakeClient, settings: Settings, store: Store) -> Eval:
    post_sets(store)
    eval_ = start_eval(make_client, settings, store, Clock())
    eval_.change("Willow", "open")
    return eval_


def finished(eval_: Eval, github_id: int, **sent: Any) -> TestClient:
    student = eval_.student(github_id)
    _, reached = answer_every_question(eval_, student, **sent)
    assert reached["screen"] == "end"
    return student


def statement_of(competency: str, point: str) -> str:
    content = DEMO_COURSE.course.competencies[competency].content.for_group("Willow")
    return next(p.statement_html for p in content.points if p.id == point)


def test_the_ending_lists_each_question_answered_under_its_points_statement(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = opened(make_client, test_settings, store)
    ada = eval_.student(ADA)
    answer_in_turn(
        ada,
        [
            {"text": "Four thousand loans."},
            {"text": "In the load test.", "link": LINK},
            {"text": "Line 12 bounds it."},
            DONT_KNOW,
            {"text": "The layout job."},
        ],
    )
    eval_.change("Willow", "close")

    shown = ending(ada)

    assert shown == {
        "screen": "choice",
        "competencies": [
            {
                "competency": "C1",
                "title": DEMO_COURSE.course.competencies["C1"].title,
                "answered": [
                    {
                        "number": 1,
                        "statement_html": statement_of("C1", "C1.b"),
                        "sent": [
                            {
                                "follow_up": False,
                                "text": "Four thousand loans.",
                                "link": None,
                            }
                        ],
                    },
                    {
                        "number": 2,
                        "statement_html": statement_of("C1", "C1.a"),
                        "sent": [
                            {
                                "follow_up": False,
                                "text": "In the load test.",
                                "link": LINK,
                            },
                            {
                                "follow_up": True,
                                "text": "Line 12 bounds it.",
                                "link": None,
                            },
                        ],
                    },
                ],
            },
            {
                "competency": "C2",
                "title": DEMO_COURSE.course.competencies["C2"].title,
                "answered": [
                    {
                        "number": 4,
                        "statement_html": statement_of("C2", "C2.a"),
                        "sent": [
                            {
                                "follow_up": False,
                                "text": "The layout job.",
                                "link": None,
                            }
                        ],
                    }
                ],
            },
        ],
        "can_do": None,
    }


def test_the_ending_holds_no_wording_no_expectation_and_nothing_ai_proposed(
    make_client: MakeClient, test_settings: Settings
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_sets(store)
    proposals = proposals_on(store, clock, Recording(clock), test_settings)
    eval_ = start_eval(make_client, test_settings, store, clock, proposals)
    eval_.change("Willow", "open")
    ada = finished(eval_, ADA, link=LINK)
    run(proposals, clock, 600)
    proposed = proposals_of(store, BY_LOGIN["ada-willow"])
    assert proposed
    kept = {p.summary for p in proposed} | {
        text
        for q in fixture_set("ada-willow")["questions"]
        for text in (
            q["wording"],
            *q["expectation"].values(),
            q.get("follow_up"),
            q.get("follow_up_fallback"),
        )
        if text
    }

    choice = ending(ada)
    said = send_can_do(ada, 1, "size a queue").json()

    for response in (json.dumps(choice), json.dumps(said)):
        assert not any(json.dumps(text)[1:-1] in response for text in kept)
    assert {key for q in answered_questions(choice) for key in q} == {
        "number",
        "statement_html",
        "sent",
    }
    assert set(said["can_do"]) == {"i_can", "sent"}


def test_the_can_do_ends_the_eval_with_its_proof_alone_and_a_restart_keeps_it(
    make_client: MakeClient, test_settings: Settings, counted_store: CountedStore
) -> None:
    store, writes = counted_store
    eval_ = opened(make_client, test_settings, store)
    ada = finished(eval_, ADA, text="The queue holds them.")
    before = writes()

    sent = send_can_do(ada, 3, "  I can say why a habit\n moves the number ")

    assert sent.status_code == 200, sent.text
    assert sent.json() == {
        "screen": "can-do",
        "competencies": [],
        "can_do": {
            "i_can": "say why a habit moves the number",
            "sent": [
                {"follow_up": False, "text": "The queue holds them.", "link": None}
            ],
        },
    }
    assert writes() == before + 1
    restarted = start_eval(make_client, test_settings, store, Clock())
    restarted.change("Willow", "open")
    assert ending(restarted.student(ADA)) == sent.json()


def test_a_second_can_do_is_refused_and_writes_nothing(
    make_client: MakeClient, test_settings: Settings, counted_store: CountedStore
) -> None:
    store, writes = counted_store
    ada = finished(opened(make_client, test_settings, store), ADA)
    first = send_can_do(ada, 1, "size a queue")
    before = writes()

    second = send_can_do(ada, 2, "bound a retry")

    assert first.status_code == 200
    assert second.status_code == 409
    assert "sent once" in second.json()["detail"]
    assert writes() == before
    assert ending(ada) == first.json()


def test_a_session_closed_before_the_end_gives_the_same_ending(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = opened(make_client, test_settings, store)
    ada = eval_.student(ADA)
    answer_in_turn(ada, [{"text": "Four thousand loans."}])
    eval_.change("Willow", "close")

    choice = ending(ada)
    sent = send_can_do(ada, 1, "size a queue")

    assert choice["screen"] == "choice"
    assert [q["number"] for q in answered_questions(choice)] == [1]
    assert sent.status_code == 200
    assert ending(ada)["can_do"] == {
        "i_can": "size a queue",
        "sent": [{"follow_up": False, "text": "Four thousand loans.", "link": None}],
    }


@pytest.mark.parametrize("closed_early", [False, True])
def test_a_student_with_only_i_dont_know_has_nothing_to_choose(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    closed_early: bool,
) -> None:
    eval_ = opened(make_client, test_settings, store)
    if closed_early:
        ada = eval_.student(ADA)
        answer_in_turn(ada, [DONT_KNOW])
        eval_.change("Willow", "close")
    else:
        ada = finished(eval_, ADA, **DONT_KNOW)

    shown = ending(ada)
    refused = send_can_do(ada, 1, "size a queue")

    assert shown == {"screen": "only-dont-know", "competencies": [], "can_do": None}
    assert refused.status_code == 422


def test_a_student_who_sent_no_answer_is_told_apart_from_i_dont_know(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = opened(make_client, test_settings, store)
    ada = eval_.student(ADA)
    eval_.change("Willow", "close")

    assert ending(ada)["screen"] == "no-answer"


def test_there_is_no_ending_before_the_eval_is_over(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    ada = eval_.student(ADA)
    before = store.writes

    def refused() -> list[int]:
        return [
            ada.get("/api/eval/ending").status_code,
            send_can_do(ada, 1, "size a queue").status_code,
        ]

    not_open = refused()
    eval_.change("Willow", "open")
    answer_in_turn(ada, [{}])
    on_a_question = refused()
    eval_.change("Willow", "pause")
    on_a_break = refused()

    assert [not_open, on_a_question, on_a_break] == [[409, 409]] * 3
    assert store.writes == before + 1


@pytest.mark.parametrize(
    ("number", "i_can"),
    [
        (2, "size a queue"),
        (42, "size a queue"),
        (1, "  \n"),
        (1, "I can"),
        (1, "size " * 100),
    ],
    ids=["i-dont-know", "no-such-question", "blank", "nothing-after", "too-long"],
)
def test_a_can_do_is_one_sentence_on_a_question_the_student_answered(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    number: int,
    i_can: str,
) -> None:
    eval_ = opened(make_client, test_settings, store)
    ada = eval_.student(ADA)
    answer_in_turn(ada, [{}, DONT_KNOW])
    eval_.change("Willow", "close")
    before = store.writes

    refused = send_can_do(ada, number, i_can)

    assert refused.status_code == 422
    assert store.writes == before
    assert ending(ada)["screen"] == "choice"


def test_no_student_sees_anothers_answers_or_can_do(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = opened(make_client, test_settings, store)
    ada, alan = eval_.student(ADA), eval_.student(ALAN)
    answer_in_turn(ada, [{"text": "Written by Ada."}])
    answer_in_turn(alan, [{"text": "Written by Alan."}])
    eval_.change("Willow", "close")

    adas_choice = ada.get("/api/eval/ending").text
    alans = send_can_do(alan, 1, "speak for Alan").text
    adas_after = ada.get("/api/eval/ending").text

    assert "Written by Ada." in adas_choice
    assert "Written by Alan." in alans
    for shown in (adas_choice, adas_after):
        assert "Alan" not in shown
    assert "Ada" not in alans
    assert adas_after == adas_choice


def test_the_ending_is_for_a_student_signed_in(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    eval_ = opened(make_client, test_settings, store)
    eval_.change("Willow", "close")

    nobody = TestClient(eval_.instructor.app)

    assert nobody.get("/api/eval/ending").status_code == 401
    assert send_can_do(nobody, 1, "size a queue").status_code == 401
    assert eval_.instructor.get("/api/eval/ending").status_code == 401
