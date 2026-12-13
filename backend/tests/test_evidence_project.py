from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx
import pytest
from conftest import (
    AFTER_THE_CLOSE,
    AFTER_THE_READING_DAY,
    Counted,
    MakeClient,
    sign_in,
)
from courses_under_test import OnTheRoster
from fastapi.testclient import TestClient

from app.evidence_panel import FakeAccessCheck, OfflineRepositoryReading, Readability
from app.settings import Settings
from app.store import InMemoryStore

C2 = "/api/competencies/C2"
DECLARATION = f"{C2}/evidence-project/declaration"
CHECK = f"{C2}/evidence-project/check"
BAKERY = {
    "url": "https://github.com/ada/bakery",
    "what_to_read": "The pipeline: .github/workflows, and pull request #4.",
}
SHARED_FOLDER = {
    "url": " https://drive.example/folder ",
    "what_to_read": "index.md: per point, the file and the minute.",
}


def installed_meanwhile(repository: str) -> Readability:
    return Readability.READABLE


def could_not_ask(repository: str) -> Readability:
    return Readability.NOT_CHECKED


@pytest.fixture
def access() -> FakeAccessCheck:
    return FakeAccessCheck(readable={"ada/bakery"})


@pytest.fixture
def signed_in(
    make_client: MakeClient,
    access: FakeAccessCheck,
    test_settings: Settings,
    student: OnTheRoster,
) -> TestClient:
    settings = test_settings.model_copy(
        update={"github_app_slug": "demo-student-connector"}
    )
    client = make_client(
        settings=settings,
        repository_reading=OfflineRepositoryReading(),
        access_check=access,
    )
    sign_in(client, student.github_id)
    return client


def test_the_panel_tells_the_student_who_reads_a_declared_project_and_what_cannot_be_read(  # noqa: E501
    signed_in: TestClient,
) -> None:
    help = signed_in.get(f"{C2}/evidence-panel").json()["help"]

    assert help["notice"] == (
        "From the Reading Day, the Instructor reads the project you declare with an "
        "AI tool: what this Evidence Reading finds feeds your Eval and your Feedback "
        "Letter. If you cannot agree to that, keep your Evidence Project instead."
    )
    assert "workflow" not in help
    assert "behind a login" in help["password_example"]
    assert "in the repository itself" in help["documentation_advice"]
    assert help["examples"] == (
        "The Course's resource on Moodle, “C1, C2, C3 in the making”, shows real "
        "evidence for each point."
    )


def test_a_readable_github_project_is_declared_once_for_its_competency(
    signed_in: TestClient, store: InMemoryStore, student: OnTheRoster
) -> None:
    before = store.writes

    declared = signed_in.post(DECLARATION, json=BAKERY).json()

    assert store.writes == before + 1
    assert declared["url"] == "https://github.com/ada/bakery"
    assert declared["what_to_read"] == BAKERY["what_to_read"]
    assert declared["access"]["status"] == "readable"
    assert declared["for_every_competency"] is False
    panel = signed_in.get(f"{C2}/evidence-panel").json()
    assert panel["declaration"]["repository"] == "ada/bakery"
    assert panel["evidence_project"] == "ada/bakery"
    assert signed_in.get(C2).json()["evidence_project"] == (
        "https://github.com/ada/bakery"
    )
    for other in ("C1", "C3"):
        panel = signed_in.get(f"/api/competencies/{other}/evidence-panel").json()
        assert panel["declaration"] is None
        assert panel["evidence_project"] == student.evidence_project


def test_a_private_github_project_not_readable_yet_says_how_to_grant_read_only_access(
    signed_in: TestClient,
) -> None:
    declared = signed_in.post(
        DECLARATION,
        json={
            "url": "https://github.com/ada/secret/tree/main/docs",
            "what_to_read": "docs",
        },
    )

    access = declared.json()["access"]
    assert access["status"] == "not-readable"
    assert access["message"] == "Not readable yet: grant read-only access."
    assert (
        "https://github.com/apps/demo-student-connector/installations/new"
        in access["how_to_make_readable"]
    )
    assert "`secret`" in access["how_to_make_readable"]
    assert declared.json()["url"] == "https://github.com/ada/secret"


def test_access_is_checked_again_on_each_view_so_a_grant_shows_without_declaring_again(
    signed_in: TestClient, access: FakeAccessCheck
) -> None:
    signed_in.post(
        DECLARATION,
        json={"url": "https://github.com/ada/secret", "what_to_read": "docs"},
    )
    access.rule = installed_meanwhile

    assert (
        signed_in.get(f"{C2}/evidence-panel").json()["declaration"]["access"]["status"]
        == "readable"
    )


def test_when_access_cannot_be_checked_it_reads_not_readable_yet_and_says_why(
    signed_in: TestClient, access: FakeAccessCheck
) -> None:
    access.rule = could_not_ask

    checked = signed_in.post(
        CHECK, json={"url": "https://github.com/ada/secret"}
    ).json()

    assert checked["status"] == "not-readable"
    assert checked["message"].startswith("Not readable yet")
    assert "could not check access just now" in checked["message"]


def test_a_gitlab_project_is_told_to_give_the_instructor_reporter_access_and_is_not_checked(  # noqa: E501
    signed_in: TestClient, access: FakeAccessCheck
) -> None:
    declared = signed_in.post(
        DECLARATION,
        json={
            "url": "https://gitlab.com/epf/team/api/-/tree/main",
            "what_to_read": "the CI",
        },
    ).json()

    assert declared["repository"] == "epf/team/api"
    assert declared["access"]["status"] == "gitlab"
    assert declared["access"]["how_to_make_readable"]
    assert access.checked == []


def test_any_https_link_is_declared_as_given_and_its_access_is_not_checked(
    signed_in: TestClient, access: FakeAccessCheck
) -> None:
    declared = signed_in.post(DECLARATION, json=SHARED_FOLDER)

    assert declared.status_code == 200
    panel = signed_in.get(f"{C2}/evidence-panel").json()
    assert panel["declaration"]["url"] == "https://drive.example/folder"
    assert panel["declaration"]["host"] == "other"
    assert panel["declaration"]["repository"] is None
    assert panel["declaration"]["access"]["status"] == "not-checkable"
    assert panel["evidence_project"] is None
    assert signed_in.get(C2).json()["evidence_project"] == (
        "https://drive.example/folder"
    )
    assert access.checked == []


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/ada",
        "https://gitlab.com/ada",
        "https://gist.github.com/ada/0a1b2c",
        "https://forge.example/ada/bakery",
        "https://video.example/watch?v=a1#t=90",
    ],
)
def test_an_address_that_names_no_github_or_gitlab_repository_is_another_link(
    signed_in: TestClient, url: str
) -> None:
    declared = signed_in.post(DECLARATION, json={"url": url, "what_to_read": "x"})

    assert declared.json()["url"] == url
    assert declared.json()["host"] == "other"


def test_another_link_gives_every_point_as_not_read_here(
    signed_in: TestClient,
) -> None:
    every_point = [
        block["id"]
        for step in signed_in.get(C2).json()["steps"]
        for block in step["blocks"]
        if block["type"] == "point"
    ]
    signed_in.post(DECLARATION, json=SHARED_FOLDER)

    panel = signed_in.get(f"{C2}/evidence-panel").json()

    assert panel["unavailable"]
    assert panel["found"] == panel["nothing_found"] == panel["received"] == []
    assert [p["point"] for p in panel["not_visible"]] == every_point != []
    assert panel["empty"] is False


def test_another_link_can_be_changed_for_a_repository_then_withdrawn(
    signed_in: TestClient,
) -> None:
    signed_in.post(DECLARATION, json=SHARED_FOLDER)
    changed = signed_in.post(DECLARATION, json=BAKERY).json()
    assert (changed["host"], changed["repository"]) == ("github", "ada/bakery")

    signed_in.post(DECLARATION, json=SHARED_FOLDER)
    assert signed_in.delete(DECLARATION).status_code == 200
    assert signed_in.get(f"{C2}/evidence-panel").json()["declaration"] is None


def test_checking_access_before_declaring_stores_nothing(
    signed_in: TestClient, store: InMemoryStore, access: FakeAccessCheck
) -> None:
    before = store.writes

    checked = signed_in.post(CHECK, json={"url": "https://github.com/ada/bakery"})

    assert checked.json()["status"] == "readable"
    assert store.writes == before
    assert access.checked == ["ada/bakery"]


def test_declaring_the_rosters_evidence_project_reads_it_as_before(
    signed_in: TestClient, student: OnTheRoster
) -> None:
    url = f"https://github.com/{student.evidence_project}"
    declared = signed_in.post(
        DECLARATION, json={"url": url, "what_to_read": "all"}
    ).json()

    assert declared["declares_roster_evidence_project"] is True
    assert declared["access"]["status"] == "readable"
    assert signed_in.get(f"{C2}/evidence-panel").json()["evidence_project"] == (
        student.evidence_project
    )


@pytest.mark.parametrize(
    "sent",
    [
        {"url": "github.com/ada/bakery", "what_to_read": "x"},
        {"url": "http://drive.example/folder", "what_to_read": "x"},
        {"url": "https:///folder", "what_to_read": "x"},
        {"url": "https://ada@drive.example/folder", "what_to_read": "x"},
        {"url": "https://ada:secret@github.com/ada/bakery", "what_to_read": "x"},
        {"url": "https://drive.example/folder and more", "what_to_read": "x"},
        {"url": "https://github.com/ada/bakery", "what_to_read": "  "},
    ],
)
def test_a_declaration_needs_an_https_link_and_what_to_read(
    signed_in: TestClient, sent: dict[str, str], store: InMemoryStore
) -> None:
    before = store.writes
    assert signed_in.post(DECLARATION, json=sent).status_code == 422
    assert store.writes == before


def test_a_declaration_can_be_changed_then_withdrawn_back_to_the_rosters(
    signed_in: TestClient, student: OnTheRoster
) -> None:
    signed_in.post(DECLARATION, json=BAKERY)
    changed = signed_in.post(
        DECLARATION,
        json={"url": "https://github.com/ada/oven", "what_to_read": "README"},
    ).json()
    assert changed["repository"] == "ada/oven"
    assert (
        signed_in.get(f"{C2}/evidence-panel").json()["evidence_project"] == "ada/oven"
    )

    withdrawn = signed_in.delete(DECLARATION)

    assert withdrawn.status_code == 200
    panel = signed_in.get(f"{C2}/evidence-panel").json()
    assert panel["declaration"] is None
    assert panel["evidence_project"] == student.evidence_project
    assert signed_in.delete(DECLARATION).status_code == 409


def test_a_declaration_for_an_unknown_competency_is_not_found(
    signed_in: TestClient, store: InMemoryStore
) -> None:
    before = store.writes
    unknown = "/api/competencies/C9/evidence-project/declaration"

    assert signed_in.post(unknown, json=BAKERY).status_code == 404
    assert signed_in.delete(unknown).status_code == 404
    assert store.writes == before


def test_a_declaration_changes_until_the_reading_day_and_no_later(
    make_client: MakeClient,
    student: OnTheRoster,
) -> None:
    def client(now: datetime) -> TestClient:
        c = make_client(
            now=now,
            repository_reading=OfflineRepositoryReading(),
            access_check=FakeAccessCheck(),
        )
        sign_in(c, student.github_id)
        return c

    open_until_reading_day = client(AFTER_THE_CLOSE)
    assert open_until_reading_day.post(DECLARATION, json=BAKERY).status_code == 200

    over = client(AFTER_THE_READING_DAY)
    assert over.post(DECLARATION, json=BAKERY).status_code == 403
    assert over.delete(DECLARATION).status_code == 403


C1 = "/api/competencies/C1"


def _rate_and_close(client: TestClient, **extra: Any) -> httpx.Response:
    client.post(
        f"{C1}/self-assessment",
        json={"levels": {"C1.a": {"level": "understand", "link": None}}},
    )
    response: httpx.Response = client.post(
        f"{C1}/close", json={"text": "My plan.", "example": "My README.", **extra}
    )
    return response


def test_the_closing_step_stores_the_panel_and_the_declaration_in_its_one_send(
    counted: Counted,
) -> None:
    client, writes = counted
    client.post(
        f"{C1}/self-assessment",
        json={"levels": {"C1.a": {"level": "understand", "link": None}}},
    )
    before = writes()

    closed = client.post(
        f"{C1}/close",
        json={"text": "My plan.", "example": "My README.", "declaration": BAKERY},
    )

    assert closed.status_code == 200
    assert writes() == before + 1
    panel = client.get(f"{C1}/evidence-panel").json()
    assert panel["declaration"]["repository"] == "ada/bakery"
    assert panel["evidence_project"] == "ada/bakery"
    assert client.get(C1).json()["evidence_project"] == "https://github.com/ada/bakery"
    assert panel["declaration"]["what_to_read"] == BAKERY["what_to_read"]
    plan = client.get(C1).json()["evidence_plan"]
    assert (plan["confirmed"], plan["version"]) == (True, 1)


def test_an_empty_plan_is_confirmed_when_every_rated_point_is_at_the_top_level(
    counted: Counted,
) -> None:
    client, _ = counted
    client.post(
        f"{C1}/self-assessment",
        json={
            "levels": {
                "C1.b": {"level": "done", "link": "https://github.com/ada/bakery"}
            }
        },
    )

    closed = client.post(
        f"{C1}/close",
        json={"text": "", "example": "My README.", "declaration": BAKERY},
    )

    assert closed.status_code == 200
    page = client.get(C1).json()
    plan = page["evidence_plan"]
    assert (plan["text"], plan["confirmed"]) == ("", True)
    assert page["evidence_project"] == "https://github.com/ada/bakery"


def test_closing_without_a_declaration_still_stores_the_panel(counted: Counted) -> None:
    client, writes = counted
    shown = client.get(f"{C1}/evidence-panel").json()
    before = writes()

    assert _rate_and_close(client).status_code == 200

    assert writes() == before + 2
    assert client.get(C1).json()["evidence_plan"]["confirmed"] is True
    assert client.get(C1).json()["evidence_project"] is None
    assert (
        client.get(f"{C1}/evidence-panel").json()["facts_computed_at"]
        == shown["facts_computed_at"]
    )
    assert client.get(f"{C1}/evidence-panel").json()["declaration"] is None


def test_a_declaration_after_the_closing_step_is_its_own_send_and_wins(
    counted: Counted,
) -> None:
    client, writes = counted
    _rate_and_close(client, declaration=BAKERY)
    before = writes()

    client.delete(f"{C1}/evidence-project/declaration")

    assert writes() == before + 1
    assert client.get(f"{C1}/evidence-panel").json()["declaration"] is None
    assert client.get(C1).json()["evidence_project"] is None


def test_the_closing_step_refuses_a_bad_declaration_and_stores_nothing(
    counted: Counted,
) -> None:
    client, writes = counted
    client.post(
        f"{C1}/self-assessment",
        json={"levels": {"C1.a": {"level": "understand", "link": None}}},
    )
    before = writes()

    refused = client.post(
        f"{C1}/close",
        json={
            "text": "p",
            "example": "e",
            "declaration": {"url": "http://example.com/x", "what_to_read": "n"},
        },
    )

    assert refused.status_code == 422
    assert writes() == before
