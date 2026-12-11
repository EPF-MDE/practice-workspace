from __future__ import annotations

from typing import Any

import httpx
from conftest import MakeClient, sign_in
from courses_under_test import OnTheRoster
from fastapi.testclient import TestClient
from test_evidence_project_reading import reading_of

from app.evidence_panel import FakeAccessCheck
from app.repository_reading import InMemoryReadings, RepositoryReader, Response
from app.roster import Student
from app.store import EvidencePlanPayload, InMemoryStore

C1 = "/api/competencies/C1"
BAKERY = {"url": "https://github.com/ada/bakery", "what_to_read": "README"}


class GitHubThatTakesMinutes:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def get(self, path: str) -> Response:
        self.calls.append(path)
        raise AssertionError(f"the closing step called GitHub: {path}")


def _closed(
    readings: InMemoryReadings,
    make_client: MakeClient,
    student: OnTheRoster,
    store: InMemoryStore,
) -> tuple[TestClient, httpx.Response, GitHubThatTakesMinutes]:
    github = GitHubThatTakesMinutes()
    client = make_client(
        store=store,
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


def _snapshot(store: InMemoryStore, student: OnTheRoster) -> dict[str, Any]:
    on_the_roster = Student(
        student.github_id, student.github_login, student.name, student.group, None
    )
    plan = store.record(on_the_roster).latest(EvidencePlanPayload, "C1")
    assert plan is not None and plan.payload.evidence_panel_snapshot is not None
    return plan.payload.evidence_panel_snapshot


def test_closing_with_a_repository_never_read_stores_the_plan_without_reading_it(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    store = InMemoryStore()
    client, closed, github = _closed(InMemoryReadings(), make_client, student, store)

    assert closed.status_code == 200
    assert github.calls == []
    plan = client.get(C1).json()["evidence_plan"]
    assert (plan["confirmed"], plan["version"]) == (True, 1)
    snapshot = _snapshot(store, student)
    assert snapshot["evidence_project"] == "ada/bakery"
    assert "not been read yet" in snapshot["unavailable"]


def test_closing_with_a_repository_already_read_snapshots_that_reading(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    readings = InMemoryReadings()
    readings.save(
        student.github_login, reading_of(student, "ada/bakery", "on the bakery")
    )

    store = InMemoryStore()
    _, closed, github = _closed(readings, make_client, student, store)

    assert closed.status_code == 200
    assert github.calls == []
    snapshot = _snapshot(store, student)
    assert snapshot["unavailable"] is None
    assert snapshot["evidence_project"] == "ada/bakery"
