import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import MakeClient, sign_in
from course_folders import on
from courses_under_test import DEMO_COURSE, CourseFolder
from fastapi.testclient import TestClient

from app.settings import Settings
from app.store import InMemoryStore

INSTRUCTOR = 9001
WILLOW_STUDENT = 1001
CEDAR_STUDENT = 1002
EVAL_DAY = "20 April 2099"
CHANGES = ("open", "pause", "resume", "close")


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def with_instructor(test_settings: Settings) -> Settings:
    return test_settings.model_copy(update={"instructor_github_id": INSTRUCTOR})


@pytest.fixture
def instructor(make_client: MakeClient, with_instructor: Settings) -> TestClient:
    client = make_client(settings=with_instructor)
    sign_in(client, INSTRUCTOR)
    return client


SignedIn = Callable[[int], TestClient]


@pytest.fixture
def make_signed_in(instructor: TestClient) -> SignedIn:
    def make(github_id: int) -> TestClient:
        client = TestClient(instructor.app)
        sign_in(client, github_id)
        return client

    return make


def change(client: TestClient, group: str, what: str) -> int:
    status: int = client.post(
        f"/api/instructor/groups/{group}/{what}",
        json={"back_at": "15:30"} if what == "pause" else None,
    ).status_code
    return status


def state(student: TestClient) -> str:
    return str(student.get("/api/eval/session").json()["state"])


def test_the_instructor_signs_in_off_the_roster_and_sees_every_group(
    make_client: MakeClient, with_instructor: Settings
) -> None:
    client = make_client(settings=with_instructor)

    landed = sign_in(client, INSTRUCTOR)

    assert landed.url.path == "/instructor"
    assert client.get("/api/instructor").json() == {"github_id": INSTRUCTOR}
    groups = client.get("/api/instructor/groups").json()
    students = {g["group"]: g.pop("students") for g in groups["groups"]}
    assert students["Willow"][0] == {
        "github_id": WILLOW_STUDENT,
        "name": "Ada Lovelace",
        "solo_session": "not-allowed",
    }
    assert {len(s) for s in students.values()} == {11, 7}
    assert groups == {
        "break_after": "C2",
        "groups": [
            {
                "group": "Willow",
                "state": "not-open",
                "eval_day": EVAL_DAY,
                "changes": ["open"],
                "back_at": None,
                "solo_session": None,
                "without_question_set": [],
                "without_evidence_record": [],
            },
            {
                "group": "Cedar",
                "state": "not-open",
                "eval_day": EVAL_DAY,
                "changes": ["open"],
                "back_at": None,
                "solo_session": None,
                "without_question_set": [],
                "without_evidence_record": [],
            },
        ],
    }


def test_the_instructor_stays_signed_in_after_asking_for_a_students_page(
    instructor: TestClient,
) -> None:
    assert instructor.get("/api/me").status_code == 401

    assert instructor.get("/api/instructor/groups").status_code == 200


def test_without_the_setting_nobody_is_the_instructor(client: TestClient) -> None:
    landed = sign_in(client, INSTRUCTOR)

    assert landed.url.path == "/not-on-the-list"
    assert client.get("/api/instructor/groups").status_code == 401
    sign_in(client, WILLOW_STUDENT)
    assert client.get("/api/me").json()["group"] == "Willow"
    assert client.get("/api/instructor/groups").status_code == 403
    assert change(client, "Willow", "open") == 403


def test_the_instructor_is_checked_on_every_request(
    instructor: TestClient, make_client: MakeClient
) -> None:
    restarted_without_the_setting = make_client()
    restarted_without_the_setting.cookies = instructor.cookies

    assert restarted_without_the_setting.get("/api/instructor").status_code == 403
    assert (
        restarted_without_the_setting.get("/api/instructor/groups").status_code == 403
    )
    assert change(restarted_without_the_setting, "Willow", "open") == 403


def test_every_instructor_endpoint_refuses_a_student_and_a_visitor(
    instructor: TestClient, make_signed_in: SignedIn
) -> None:
    student = make_signed_in(WILLOW_STUDENT)
    visitor = TestClient(instructor.app)

    for who, status in ((student, 403), (visitor, 401)):
        assert who.get("/api/instructor").status_code == status
        assert who.get("/api/instructor/groups").status_code == status
        for what in CHANGES:
            assert change(who, "Willow", what) == status
    assert state(student) == "not-open"


def test_a_group_goes_from_not_open_to_closed_through_open_and_paused(
    instructor: TestClient, make_signed_in: SignedIn
) -> None:
    willow = make_signed_in(WILLOW_STUDENT)
    seen = [state(willow)]

    for what in ("open", "pause", "resume", "pause", "resume", "close"):
        assert change(instructor, "Willow", what) == 200
        seen.append(state(willow))

    assert seen == ["not-open", "open", "paused", "open", "paused", "open", "closed"]


def test_each_group_session_names_the_changes_it_accepts_now(
    instructor: TestClient,
) -> None:
    def accepted() -> list[str]:
        response = instructor.get("/api/instructor/groups").json()
        return list(response["groups"][0]["changes"])

    seen = [accepted()]
    for what in ("open", "pause", "close"):
        change(instructor, "Willow", what)
        seen.append(accepted())

    assert seen == [["open"], ["pause", "close"], ["resume", "close"], []]


def test_a_paused_group_can_be_closed(instructor: TestClient) -> None:
    for what in ("open", "pause", "close"):
        assert change(instructor, "Cedar", what) == 200


@pytest.mark.parametrize(
    ("before", "refused"),
    [
        ((), "pause"),
        ((), "resume"),
        ((), "close"),
        (("open",), "open"),
        (("open",), "resume"),
        (("open", "pause"), "open"),
        (("open", "pause"), "pause"),
        (("open", "close"), "open"),
        (("open", "close"), "pause"),
        (("open", "close"), "resume"),
        (("open", "close"), "close"),
    ],
)
def test_any_other_change_is_refused(
    instructor: TestClient, before: tuple[str, ...], refused: str
) -> None:
    for what in before:
        assert change(instructor, "Willow", what) == 200
    held = instructor.get("/api/instructor/groups").json()

    response = instructor.post(
        f"/api/instructor/groups/Willow/{refused}", json={"back_at": "15:30"}
    )

    assert response.status_code == 409
    assert "Willow" in response.json()["detail"]
    assert instructor.get("/api/instructor/groups").json() == held


def test_an_unknown_group_or_change_is_refused(instructor: TestClient) -> None:
    assert change(instructor, "Oak", "open") == 404
    assert change(instructor, "Willow", "restart") == 422


def test_one_groups_session_never_changes_anothers(
    instructor: TestClient, make_signed_in: SignedIn
) -> None:
    cedar = make_signed_in(CEDAR_STUDENT)

    change(instructor, "Willow", "open")
    change(instructor, "Willow", "pause")

    assert state(cedar) == "not-open"
    assert change(instructor, "Cedar", "open") == 200
    change(instructor, "Willow", "close")
    assert state(cedar) == "open"


def test_a_group_session_is_never_written_to_the_store(
    instructor: TestClient, store: InMemoryStore
) -> None:
    before = store.writes

    for what in ("open", "pause", "resume", "close"):
        change(instructor, "Willow", what)

    assert store.writes == before


def test_a_students_page_gives_the_evals_day_and_no_time(
    make_signed_in: SignedIn,
) -> None:
    for github_id, group in (
        (WILLOW_STUDENT, "Willow"),
        (CEDAR_STUDENT, "Cedar"),
    ):
        assert make_signed_in(github_id).get("/api/eval/session").json() == {
            "group": group,
            "state": "not-open",
            "eval_day": EVAL_DAY,
            "changes": ["open"],
            "back_at": None,
            "solo_session": None,
        }


def test_a_visitor_has_no_eval_page(client: TestClient) -> None:
    assert client.get("/api/eval/session").status_code == 401
    assert client.get("/api/eval/question").status_code == 401


def test_the_eval_is_refused_before_opening_while_paused_and_after_closing(
    instructor: TestClient, make_signed_in: SignedIn
) -> None:
    willow = make_signed_in(WILLOW_STUDENT)

    def asked() -> tuple[int, str]:
        response = willow.get("/api/eval/question")
        return response.status_code, response.json().get("detail", "")

    refused_before = asked()
    change(instructor, "Willow", "open")
    while_open = asked()
    change(instructor, "Willow", "pause")
    refused_paused = asked()
    change(instructor, "Willow", "close")
    refused_closed = asked()

    assert refused_before == (
        409,
        "Your Group's session is not open: the Instructor opens it.",
    )
    assert while_open[0] == 200
    assert refused_paused[0] == 409
    assert "paused" in refused_paused[1]
    assert refused_closed[0] == 409
    assert "closed" in refused_closed[1]


def test_a_course_without_an_eval_shows_no_eval_page(
    make_client: MakeClient, with_instructor: Settings, tmp_path: Path
) -> None:
    folder = shutil.copytree(DEMO_COURSE.folder, tmp_path / "course")
    (folder / "eval.toml").unlink()
    client = make_client(settings=on(with_instructor, folder))

    sign_in(client, WILLOW_STUDENT)
    assert client.get("/api/eval/session").status_code == 404
    assert client.get("/api/eval/question").status_code == 404
    sign_in(client, INSTRUCTOR)
    assert client.get("/api/instructor/groups").status_code == 404
    assert change(client, "Willow", "open") == 404


def test_a_pause_says_when_the_group_is_back(
    instructor: TestClient, make_signed_in: SignedIn
) -> None:
    willow = make_signed_in(WILLOW_STUDENT)
    change(instructor, "Willow", "open")

    no_time = instructor.post("/api/instructor/groups/Willow/pause")
    paused = instructor.post(
        "/api/instructor/groups/Willow/pause", json={"back_at": "10:45"}
    )
    while_paused = willow.get("/api/eval/session").json()["back_at"]
    change(instructor, "Willow", "resume")

    assert no_time.status_code == 422
    assert paused.json()["back_at"] == "10:45"
    assert while_paused == "10:45"
    assert willow.get("/api/eval/session").json()["back_at"] is None
