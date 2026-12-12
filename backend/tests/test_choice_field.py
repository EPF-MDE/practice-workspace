from pathlib import Path

import pytest
from conftest import MakeClient, sign_in, store_on
from course_folders import with_every_competency, write_course_folder
from courses_under_test import TWO_GROUP_FIXTURE, CourseFolder
from fake_github import FakeGitHub
from fastapi.testclient import TestClient

from app.settings import Settings
from app.store import InMemoryStore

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
    sent = signed_in.post(ANSWER, json={"fields": {"red": "test", "why": ""}})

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
    signed_in.post(ANSWER, json={"fields": {"red": "none", "why": ""}})
    assert red()["correct"] == "test"


@pytest.mark.parametrize("on", ["memory", "github"])
def test_a_competency_check_is_sent_once_and_keeps_its_first_answer(
    make_client: MakeClient, settings: Settings, on: str
) -> None:
    memory, github = InMemoryStore(), FakeGitHub()
    client = make_client(
        settings=settings, store=memory if on == "memory" else store_on(github)
    )
    sign_in(client, TWO_GROUP_FIXTURE.student.github_id)

    def writes() -> int:
        return memory.writes if on == "memory" else github.write_requests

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
