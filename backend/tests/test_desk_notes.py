from typing import Any

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from desk_helpers import answered, detail_of, note
from eval_path_helpers import ADA, GRACE, Clock, Eval, answer, post_sets, start_eval
from fastapi.testclient import TestClient

from app.roster import Student
from app.settings import Settings
from app.store import DeskNotePayload, InMemoryStore, StoreUnavailable

LENDLY = "https://github.com/ada-willow/lendly"
ASKED = "Which step would you check first?"
SETTLED = "Checked the queue's length: understood."


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def opened(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> Eval:
    post_sets(store)
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    return eval_


@pytest.fixture
def eval_(
    make_client: MakeClient, test_settings: Settings, store: InMemoryStore
) -> Eval:
    return opened(make_client, test_settings, store)


def test_a_desk_note_is_one_write_tied_to_its_answer(
    eval_: Eval, store: InMemoryStore
) -> None:
    ada = eval_.student(ADA)
    answer(ada, 1)
    answer(ada, 2, link=LENDLY)
    answer(ada, 2, follow_up=True, text="Line 12.")
    before = store.writes

    saved = note(eval_.instructor, ADA, 2, follow_up=True)

    assert saved.status_code == 200, saved.text
    assert store.writes - before == 1
    second = answered(detail_of(eval_.instructor, ADA))[2]
    assert second["answer"]["desk_notes"] == []
    assert [
        (n["asked"], n["settled_by"])
        for n in second["follow_up"]["answer"]["desk_notes"]
    ] == [(ASKED, SETTLED)]
    assert answered(saved.json()) == answered(detail_of(eval_.instructor, ADA))


def test_a_second_note_on_the_same_answer_keeps_the_first(eval_: Eval) -> None:
    answer(eval_.student(ADA), 1)

    note(eval_.instructor, ADA, 1)
    note(eval_.instructor, ADA, 1, asked="And then?", settled_by="It holds.")

    notes = answered(detail_of(eval_.instructor, ADA))[1]["answer"]["desk_notes"]
    assert [(n["asked"], n["settled_by"]) for n in notes] == [
        (ASKED, SETTLED),
        ("And then?", "It holds."),
    ]


@pytest.mark.parametrize(
    ("question", "fields", "status"),
    [
        (3, {}, 404),
        (1, {"follow_up": True}, 404),
        (1, {"asked": " "}, 422),
        (1, {"settled_by": ""}, 422),
    ],
)
def test_a_note_on_no_answer_or_left_empty_is_refused_and_writes_nothing(
    eval_: Eval,
    store: InMemoryStore,
    question: int,
    fields: dict[str, Any],
    status: int,
) -> None:
    answer(eval_.student(ADA), 1)
    before = store.writes

    refused = note(eval_.instructor, ADA, question, **fields)

    assert refused.status_code == status
    assert store.writes == before


class RefusingStore(InMemoryStore):
    def send_desk_note(
        self, student: Student, competency: str, note: DeskNotePayload
    ) -> Any:
        raise StoreUnavailable("GitHub answered 502")


def test_when_the_store_refuses_a_note_it_says_so_and_holds_none(
    make_client: MakeClient, test_settings: Settings
) -> None:
    store = RefusingStore()
    eval_ = opened(make_client, test_settings, store)
    answer(eval_.student(ADA), 1)

    refused = note(eval_.instructor, ADA, 1)

    assert refused.status_code == 503
    assert answered(detail_of(eval_.instructor, ADA))[1]["answer"]["desk_notes"] == []


def test_a_student_is_refused_the_detail_the_desk_and_the_notes(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    answer(ada, 1)

    asked = [
        ada.get(f"/api/instructor/groups/Willow/students/{ADA}"),
        note(ada, ADA, 1),
        ada.put(
            f"/api/instructor/students/{ADA}/at-the-desk", json={"at_the_desk": True}
        ),
        TestClient(ada.app).get(f"/api/instructor/groups/Willow/students/{ADA}"),
    ]

    assert [r.status_code for r in asked] == [403, 403, 403, 401]
    assert answered(detail_of(eval_.instructor, ADA))[1]["answer"]["desk_notes"] == []


def test_no_student_response_shows_a_desk_note(eval_: Eval) -> None:
    ada = eval_.student(ADA)
    answer(ada, 1)
    note(eval_.instructor, ADA, 1)

    responses = [
        ada.get("/api/eval/question").text,
        ada.get("/api/eval/session").text,
        answer(ada, 2).text,
        ada.get("/api/me").text,
    ]

    for response in responses:
        assert ASKED not in response
        assert SETTLED not in response


def test_a_note_for_a_student_of_another_group_is_not_found(eval_: Eval) -> None:
    assert note(eval_.instructor, GRACE, 1).status_code == 404
