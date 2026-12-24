import pytest
from conftest import CountedStore, MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import (
    ADA,
    GRACE,
    IDA_WITHOUT_A_SET,
    Clock,
    answer,
    answer_every_question,
    fixture_set,
    post_sets,
    screen,
    start_eval,
)

from app.settings import Settings
from app.store import InMemoryStore

ADA_LOGIN = "ada-willow"
A_LINK = "https://github.com/ada-willow/lendly/pull/7"


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def test_a_student_answers_one_question_at_a_time_to_the_end_screen(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    questions = fixture_set(ADA_LOGIN)["questions"]

    shown, current = answer_every_question(eval_, ada)

    assert current == {"screen": "end", "question": None, "rules": None}
    assert screen(ada) == current
    assert answer(ada, len(questions)).status_code == 409
    assert [(q["number"], q["total"]) for q in shown] == [
        (n, len(questions)) for n in range(1, len(questions) + 1)
    ]
    assert [(q["wording"], q["competency"]) for q in shown] == [
        (q["wording"], q["competency"]) for q in questions
    ]
    assert {q["budget_minutes"] for q in shown} == {50}


def test_a_question_says_whether_it_calls_for_a_link_and_never_its_type(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")

    shown, _ = answer_every_question(eval_, eval_.student(ADA), link=A_LINK)

    types = {q["number"]: q["type"] for q in fixture_set(ADA_LOGIN)["questions"]}
    called = {(types[q["number"]], q["asked"]): q["calls_for_a_link"] for q in shown}
    assert called == {
        ("common", "question"): False,
        ("show", "question"): True,
        ("show", "follow-up"): True,
        ("course-material", "question"): False,
        ("apply", "question"): True,
    }


def test_no_student_response_holds_what_the_question_set_keeps_for_the_instructor(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    kept = {
        text
        for q in fixture_set(ADA_LOGIN)["questions"]
        for text in (
            *q["expectation"].values(),
            q.get("follow_up"),
            q.get("follow_up_fallback"),
            q.get("follow_up_link"),
        )
        if text
    }

    responses = [ada.get("/api/eval/session").text, ada.get("/api/eval/question").text]
    responses.append(answer(ada, 1).text)
    responses.append(answer(ada, 2, dont_know=True, text="").text)
    question = screen(ada)["question"]

    assert set(question) == {
        "number",
        "total",
        "asked",
        "wording",
        "link",
        "calls_for_a_link",
        "competency",
        "budget_minutes",
        "seconds_spent",
        "question_set_version",
        "draft",
    }
    for response in responses:
        assert not any(text in response for text in kept)
        assert "reading_day_level" not in response


@pytest.mark.parametrize(
    "link",
    [
        "https://github.com/ada-willow/lendly/pull/3",
        "https://gitlab.com/ada/lendly/-/blob/main/README.md",
        "https://docs.example.org/a page?x=1#top".replace(" ", "%20"),
    ],
)
def test_any_https_link_is_taken(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore, link: str
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)

    before = store.writes

    sent = answer(ada, 1, link=link)

    assert sent.status_code == 200
    assert sent.json()["question"]["number"] == 2
    assert store.writes == before + 1


@pytest.mark.parametrize(
    "link",
    ["http://github.com/ada", "github.com/ada", "ftp://x.org/a", "https://", "a b"],
)
def test_anything_but_an_https_link_is_refused_with_a_clear_message(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore, link: str
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    before = store.writes

    sent = answer(ada, 1, link=link)

    assert sent.status_code == 422
    assert "https" in sent.json()["detail"]
    assert store.writes == before
    assert screen(ada)["question"]["number"] == 1


def test_an_answer_is_a_text_or_i_dont_know(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)

    empty = answer(ada, 1, text="  ")
    both = answer(ada, 1, dont_know=True)
    dont_know = answer(ada, 1, text="", dont_know=True)

    assert empty.status_code == 422
    assert both.status_code == 422
    assert dont_know.status_code == 200
    assert dont_know.json()["question"]["number"] == 2


def test_one_answer_makes_one_store_write_and_cannot_be_sent_twice(
    make_client: MakeClient, test_settings: Settings, counted_store: CountedStore
) -> None:
    store, writes = counted_store
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    screen(ada)
    before = writes()

    first = answer(ada, 1)
    after_one = writes()
    again = answer(ada, 1)

    assert first.status_code == 200
    assert first.json()["question"]["number"] == 2
    assert after_one == before + 1
    assert again.status_code == 409
    assert writes() == after_one


def test_the_answer_endpoint_is_refused_unless_the_session_is_open(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    ada = eval_.student(ADA)

    before = store.writes

    refused = [answer(ada, 1).status_code]
    eval_.change("Willow", "open")
    eval_.change("Willow", "pause")
    refused.append(answer(ada, 1).status_code)
    refused.append(ada.get("/api/eval/question").status_code)
    eval_.change("Willow", "close")
    refused.append(answer(ada, 1).status_code)

    assert refused == [409, 409, 409, 409]
    assert store.writes == before


def test_a_student_without_a_question_set_calls_the_instructor_who_sees_their_name(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    before = eval_.instructor.get("/api/instructor/groups").json()["groups"]
    eval_.change("Willow", "open")

    ida = eval_.student(IDA_WITHOUT_A_SET)
    groups = eval_.instructor.get("/api/instructor/groups").json()["groups"]

    assert screen(ida) == {"screen": "no-question-set", "question": None, "rules": None}
    assert answer(ida, 1).status_code == 409
    assert before[0]["without_question_set"] == []
    willow = next(g for g in groups if g["group"] == "Willow")
    assert "Ida Rhodes" in willow["without_question_set"]
    assert "Ada Lovelace" not in willow["without_question_set"]
    assert screen(eval_.student(ADA))["screen"] == "question"


def test_each_group_reads_its_own_students_sets(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Cedar", "open")

    first = screen(eval_.student(GRACE))["question"]

    assert first["wording"] == fixture_set("grace-cedar")["questions"][0]["wording"]
