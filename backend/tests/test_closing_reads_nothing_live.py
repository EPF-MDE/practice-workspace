from __future__ import annotations

import httpx
from conftest import MakeClient, sign_in
from courses_under_test import OnTheRoster
from fastapi.testclient import TestClient
from test_evidence_project_reading import reading_of

from app.evidence_panel import FakeAccessCheck
from app.repository_reading import InMemoryReadings, RepositoryReader, Response

C1 = "/api/competencies/C1"
BAKERY = {"url": "https://github.com/ada/bakery", "what_to_read": "README"}


class GitHubThatMustNotBeCalled:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def get(self, path: str) -> Response:
        self.calls.append(path)
        raise AssertionError(f"the closing step called GitHub: {path}")


def _closed(
    readings: InMemoryReadings, make_client: MakeClient, student: OnTheRoster
) -> tuple[TestClient, httpx.Response, GitHubThatMustNotBeCalled]:
    github = GitHubThatMustNotBeCalled()
    client = make_client(
        repository_reading=RepositoryReader(github, readings),
        access_check=FakeAccessCheck(),
    )
    sign_in(client, student.github_id)
    client.post(
        f"{C1}/self-assessment",
        json={"levels": {"C1.a": {"level": "understand", "link": None}}},
    )
    closed = client.post(
        f"{C1}/close",
        json={"text": "My plan.", "example": "My README.", "declaration": BAKERY},
    )
    return client, closed, github


def test_closing_with_a_repository_never_read_stores_the_plan_without_reading_it(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    client, closed, github = _closed(InMemoryReadings(), make_client, student)

    assert closed.status_code == 200
    assert github.calls == []
    plan = client.get(C1).json()["evidence_plan"]
    assert (plan["confirmed"], plan["version"]) == (True, 1)


def test_closing_with_a_repository_already_read_reads_nothing_more(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    readings = InMemoryReadings()
    readings.save(
        student.github_login, reading_of(student, "ada/bakery", "on the bakery")
    )

    client, closed, github = _closed(readings, make_client, student)

    assert closed.status_code == 200
    assert github.calls == []
    assert client.get(C1).json()["evidence_plan"]["confirmed"] is True
