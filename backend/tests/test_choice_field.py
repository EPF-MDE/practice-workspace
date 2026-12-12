from pathlib import Path

import pytest
from conftest import CountedStore, MakeClient, sign_in
from course_folders import with_every_competency, write_course_folder
from courses_under_test import TWO_GROUP_FIXTURE, CourseFolder
from fastapi.testclient import TestClient

from app.roster import Student
from app.settings import Settings

CONTENT = """## Predict the red {#predict minutes=10}

::: field {#red kind=choice options="none|architecture|test" correct="test"}
Which job goes red?
:::

::: field {#why kind=line}
Why?
:::

::: answer
REFERENCE: `test` goes red.
:::
"""
PAGE = "/api/competencies/C2"
ANSWER = f"{PAGE}/steps/predict/answer"


@pytest.fixture
def course() -> CourseFolder:
    return TWO_GROUP_FIXTURE


@pytest.fixture
def settings(test_settings: Settings, tmp_path: Path) -> Settings:
    write_course_folder(tmp_path, with_every_competency(C2=CONTENT))
    return test_settings.model_copy(update={"course_folder": str(tmp_path)})


@pytest.fixture
def signed_in(make_client: MakeClient, settings: Settings) -> TestClient:
    client = make_client(settings=settings)
    sign_in(client, TWO_GROUP_FIXTURE.student.github_id)
    return client


def test_the_page_serves_a_choice_field_with_its_options(signed_in: TestClient) -> None:
    (step,) = signed_in.get(PAGE).json()["steps"]
    red = next(b for b in step["blocks"] if b["type"] == "field" and b["id"] == "red")

    assert (red["kind"], red["options"]) == ("choice", ["none", "architecture", "test"])


def test_an_option_is_stored_and_releases_the_answer(signed_in: TestClient) -> None:
    sent = signed_in.post(
        ANSWER, json={"fields": {"red": "test", "why": "it runs the tests"}}
    )

    assert sent.status_code == 200
    assert "REFERENCE" in sent.json()["unlocked"][0]
    (step,) = signed_in.get(PAGE).json()["steps"]
    assert step["sent"]["fields"]["red"] == "test"


def test_a_value_that_is_not_an_option_is_refused(signed_in: TestClient) -> None:
    refused = signed_in.post(ANSWER, json={"fields": {"red": "deploy to Mars"}})

    assert refused.status_code == 422
    assert "red" in refused.json()["detail"]


def test_the_correct_option_is_withheld_until_the_answer_is_sent(
    signed_in: TestClient,
) -> None:
    def red() -> dict[str, object]:
        (step,) = signed_in.get(PAGE).json()["steps"]
        return next(b for b in step["blocks"] if b.get("id") == "red")

    assert red()["correct"] is None
    signed_in.post(ANSWER, json={"fields": {"red": "none", "why": "a"}})
    assert red()["correct"] == "test"


def test_a_competency_check_is_sent_once_and_keeps_its_first_answer(
    make_client: MakeClient, settings: Settings, counted_store: CountedStore
) -> None:
    client = make_client(settings=settings, store=counted_store.store)
    sign_in(client, TWO_GROUP_FIXTURE.student.github_id)
    writes = counted_store.writes

    assert client.post(ANSWER, json={"fields": {"red": "none", "why": "a"}}).is_success
    after_the_first = writes()
    again = client.post(ANSWER, json={"fields": {"red": "test", "why": "b"}})

    assert again.status_code == 409
    assert again.json()["detail"]
    assert writes() == after_the_first
    (step,) = client.get(PAGE).json()["steps"]
    red = next(b for b in step["blocks"] if b.get("id") == "red")
    assert step["sent"]["fields"] == {"red": "none", "why": "a"}
    assert step["sent"]["version"] == 1
    assert red["correct"] == "test"


def test_a_step_with_no_correct_option_can_still_be_sent_again(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    unmarked = CONTENT.replace(' correct="test"', "")
    write_course_folder(tmp_path, with_every_competency(C2=unmarked))
    client = make_client(
        settings=test_settings.model_copy(update={"course_folder": str(tmp_path)})
    )
    sign_in(client, TWO_GROUP_FIXTURE.student.github_id)

    client.post(ANSWER, json={"fields": {"red": "none", "why": "a"}})
    again = client.post(ANSWER, json={"fields": {"red": "test", "why": "b"}})

    assert again.is_success
    (step,) = client.get(PAGE).json()["steps"]
    assert (step["sent"]["version"], step["sent"]["fields"]["red"]) == (2, "test")


@pytest.mark.parametrize(
    "fields",
    [
        {"red": "test", "why": ""},
        {"red": "test", "why": "  \n "},
        {"red": "test"},
    ],
    ids=["empty", "whitespace only", "absent"],
)
def test_a_competency_check_is_refused_until_every_field_is_answered(
    make_client: MakeClient,
    settings: Settings,
    counted_store: CountedStore,
    fields: dict[str, str],
) -> None:
    client = make_client(settings=settings, store=counted_store.store)
    sign_in(client, TWO_GROUP_FIXTURE.student.github_id)
    before = counted_store.writes()

    refused = client.post(ANSWER, json={"fields": fields})

    assert refused.status_code == 422
    assert "why" in refused.json()["detail"]
    assert counted_store.writes() == before
    (step,) = client.get(PAGE).json()["steps"]
    assert step["sent"] is None
    complete = client.post(ANSWER, json={"fields": {"red": "test", "why": "a"}})
    assert complete.status_code == 200


def test_a_step_with_no_correct_option_is_sent_with_one_field_answered(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    unmarked = CONTENT.replace(' correct="test"', "")
    write_course_folder(tmp_path, with_every_competency(C2=unmarked))
    client = make_client(
        settings=test_settings.model_copy(update={"course_folder": str(tmp_path)})
    )
    sign_in(client, TWO_GROUP_FIXTURE.student.github_id)

    sent = client.post(ANSWER, json={"fields": {"red": "", "why": "a"}})

    assert sent.status_code == 200
    (step,) = client.get(PAGE).json()["steps"]
    assert step["sent"]["fields"]["why"] == "a"


def test_the_page_says_which_steps_hold_a_competency_check_before_the_send(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    unmarked = CONTENT.replace(' correct="test"', "").replace("{#predict", "{#plain")
    write_course_folder(tmp_path, with_every_competency(C2=CONTENT + unmarked))
    client = make_client(
        settings=test_settings.model_copy(update={"course_folder": str(tmp_path)})
    )
    sign_in(client, TWO_GROUP_FIXTURE.student.github_id)

    steps = {s["id"]: s for s in client.get(PAGE).json()["steps"]}

    assert steps["predict"]["has_competency_check"] is True
    assert steps["plain"]["has_competency_check"] is False
    red = next(b for b in steps["predict"]["blocks"] if b.get("id") == "red")
    assert red["correct"] is None


def on_the_roster() -> Student:
    course = TWO_GROUP_FIXTURE
    github_id = course.student.github_id
    return next(s for s in course.roster(course.roster_csv) if s.github_id == github_id)


def test_an_incomplete_answer_stored_before_the_rule_stays_sent_and_locked(
    make_client: MakeClient, settings: Settings, counted_store: CountedStore
) -> None:
    counted_store.store.send_answer(
        on_the_roster(), "C2", "predict", {"red": "none", "why": ""}
    )
    client = make_client(settings=settings, store=counted_store.store)
    sign_in(client, TWO_GROUP_FIXTURE.student.github_id)

    (step,) = client.get(PAGE).json()["steps"]
    red = next(b for b in step["blocks"] if b.get("id") == "red")
    assert step["sent"]["fields"] == {"red": "none", "why": ""}
    assert step["sent"]["version"] == 1
    assert red["correct"] == "test"
    again = client.post(ANSWER, json={"fields": {"red": "test", "why": "b"}})
    assert again.status_code == 409
