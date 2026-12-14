import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import keep_record, label, propose, rows
from defocus_helpers import because, came_back
from desk_helpers import answered, detail_of
from eval_path_helpers import (
    ADA,
    GRACE,
    Clock,
    Eval,
    answer,
    fixture_set,
    post_sets,
    screen,
    start_eval,
)

from app.settings import Settings
from app.store import InMemoryStore

LENDLY = "https://github.com/ada-willow/lendly"


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def eval_(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> Eval:
    post_sets(store)
    started = start_eval(make_client, test_settings, store, Clock())
    started.change("Willow", "open")
    return started


def test_the_detail_shows_each_answer_beside_its_question_and_proposal(
    eval_: Eval, store: InMemoryStore
) -> None:
    keep_record(store, ADA, "proposed", {"C1.b": "done"})
    ada = eval_.student(ADA)
    screen(ada)
    came_back(ada, 40)
    assert because(ada, "Read the course page.").status_code == 200
    answer(ada, 1, text="Twice the loans, so twice the number.")
    propose(
        store,
        ADA,
        "C1",
        1,
        point="C1.b",
        level="understand",
        quote="twice the number",
        link_read=False,
        summary="Derives it, without the steps.",
    )

    detail = detail_of(eval_.instructor, ADA)
    first = answered(detail)[1]
    written = fixture_set("ada-willow")["questions"][0]

    assert (detail["name"], detail["at_the_desk"]) == ("Ada Lovelace", False)
    assert detail["summary"] == "Derives it, without the steps."
    assert first["wording"] == written["wording"]
    assert first["expectation"] == [
        {"level": label(level), "expectation": text}
        for level, text in written["expectation"].items()
    ]
    assert first["answer"]["text"] == "Twice the loans, so twice the number."
    assert first["answer"]["defocus"] == [
        {"seconds": 40, "reason": "Read the course page."}
    ]
    assert first["answer"]["proposal"] | {"summary": None} == {
        "level": label("understand"),
        "verdict": None,
        "quote": "twice the number",
        "link_read": False,
        "borderline": False,
        "strong_after_defocus": False,
        "summary": None,
    }
    assert first["point"]["reading_day_level"] == label("done")
    assert first["answer"]["desk_notes"] == []


def test_the_summary_is_the_latest_proposals(eval_: Eval, store: InMemoryStore) -> None:
    ada = eval_.student(ADA)
    answer(ada, 1)
    answer(ada, 2)
    propose(store, ADA, "C1", 1, point="C1.b", level="redo", summary="First.")
    propose(store, ADA, "C1", 2, point="C1.a", level="redo", summary="Then.")

    assert detail_of(eval_.instructor, ADA)["summary"] == "Then."


def test_a_follow_up_not_shown_is_there_to_ask_at_the_desk(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    answer(ada, 1)
    answer(ada, 2, text="", dont_know=True)
    written = fixture_set("ada-willow")["questions"]

    shown = answered(detail_of(eval_.instructor, ADA))

    assert shown[1]["to_ask_at_the_desk"] == written[0]["follow_up"]
    assert shown[2]["to_ask_at_the_desk"] == written[1]["follow_up"]
    assert (shown[1]["follow_up"], shown[2]["follow_up"]) == (None, None)
    assert shown[2]["answer"]["dont_know"] is True


def test_a_follow_up_shown_is_not_asked_again_and_its_level_settles_the_point(
    eval_: Eval, store: InMemoryStore
) -> None:
    ada = eval_.student(ADA)
    answer(ada, 1)
    answer(ada, 2, link=LENDLY)
    propose(store, ADA, "C1", 2, point="C1.a", level="redo", quote="My answer.")
    waiting = answered(detail_of(eval_.instructor, ADA))[2]
    answer(ada, 2, follow_up=True, text="Line 12 counts them.")
    propose(
        store, ADA, "C1", 2, follow_up=True, point="C1.a", level="done", link_read=True
    )

    settled = answered(detail_of(eval_.instructor, ADA))[2]
    written = fixture_set("ada-willow")["questions"][1]

    assert waiting["to_ask_at_the_desk"] is None
    assert waiting["follow_up"] == {
        "wording": written["follow_up"],
        "link": LENDLY,
        "answer": None,
    }
    assert settled["answer"]["link"] == LENDLY
    assert settled["answer"]["proposal"]["level"] == label("redo")
    assert settled["follow_up"]["answer"]["text"] == "Line 12 counts them."
    assert settled["follow_up"]["answer"]["proposal"]["level"] == label("done")
    assert settled["follow_up"]["answer"]["proposal"]["link_read"] is True
    assert settled["point"]["level"] == label("done")


def test_at_the_desk_goes_on_and_off_and_shows_on_the_row_and_the_detail(
    eval_: Eval,
) -> None:
    def mark(at: bool) -> None:
        response = eval_.instructor.put(
            f"/api/instructor/students/{ADA}/at-the-desk", json={"at_the_desk": at}
        )
        assert response.status_code == 200, response.text

    answer(eval_.student(ADA), 1)
    mark(True)
    on = (rows(eval_.instructor)["ada-willow"], detail_of(eval_.instructor, ADA))
    mark(False)
    off = (rows(eval_.instructor)["ada-willow"], detail_of(eval_.instructor, ADA))

    assert [shown["at_the_desk"] for shown in on] == [True, True]
    assert [shown["at_the_desk"] for shown in off] == [False, False]
    assert on[0]["github_id"] == ADA


def test_a_student_not_in_the_group_is_not_found(eval_: Eval) -> None:
    elsewhere = eval_.instructor.get(f"/api/instructor/groups/Willow/students/{GRACE}")
    unknown = eval_.instructor.get("/api/instructor/groups/Willow/students/4242")

    assert (elsewhere.status_code, unknown.status_code) == (404, 404)


def test_before_the_group_opens_the_detail_holds_no_answer(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> None:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())

    detail = detail_of(eval_.instructor, ADA)

    assert (detail["answers"], detail["summary"]) == ([], None)
