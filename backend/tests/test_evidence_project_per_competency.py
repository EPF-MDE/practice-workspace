from __future__ import annotations

from typing import Any

import pytest
from conftest import MakeClient, sign_in
from courses_under_test import READS_NOTHING_FIXTURE, CourseFolder, OnTheRoster
from fastapi.testclient import TestClient

from app.evidence_panel import FakeAccessCheck, OfflineRepositoryReading
from app.repository_reading.batch import evidence_projects
from app.roster import Repository, Student
from app.store import DeclarationPayload, EvidencePlanPayload, InMemoryStore

COMPETENCIES = ("C1", "C2", "C3")
FOR_EVERY_COMPETENCY = None
A = "ada/a-project"
B = "ada/b-project"


def competency(c: str) -> str:
    return f"/api/competencies/{c}"


def declaration(c: str) -> str:
    return f"{competency(c)}/evidence-project/declaration"


def declared_before(repository: str) -> DeclarationPayload:
    return DeclarationPayload(
        url=f"https://github.com/{repository}",
        what_to_read="The README.",
        repository_path=Repository(repository),
        host="github",
        access_when_declared="readable",
    )


def on_the_roster(course: CourseFolder, student: OnTheRoster) -> Student:
    return next(
        s for s in course.roster(course.roster_csv) if s.github_id == student.github_id
    )


@pytest.fixture
def signed_in(make_client: MakeClient, student: OnTheRoster) -> TestClient:
    client = make_client(
        repository_reading=OfflineRepositoryReading(),
        access_check=FakeAccessCheck(),
    )
    sign_in(client, student.github_id)
    return client


def panel(client: TestClient, c: str) -> dict[str, Any]:
    body: dict[str, Any] = client.get(f"{competency(c)}/evidence-panel").json()
    return body


def projects(client: TestClient) -> dict[str, str | None]:
    return {c: panel(client, c)["evidence_project"] for c in COMPETENCIES}


def declare(client: TestClient, c: str, repository: str) -> None:
    assert client.post(
        declaration(c),
        json={"url": f"https://github.com/{repository}", "what_to_read": "All."},
    ).is_success


def test_a_declaration_for_one_competency_leaves_the_others_on_the_one_declared_before(  # noqa: E501
    signed_in: TestClient,
    store: InMemoryStore,
    course: CourseFolder,
    student: OnTheRoster,
) -> None:
    ada = on_the_roster(course, student)
    store.send_declaration(ada, FOR_EVERY_COMPETENCY, declared_before(A))

    declare(signed_in, "C2", B)

    assert projects(signed_in) == {"C1": A, "C2": B, "C3": A}
    assert panel(signed_in, "C1")["declaration"]["for_every_competency"] is True
    assert panel(signed_in, "C2")["declaration"]["for_every_competency"] is False

    assert signed_in.delete(declaration("C2")).status_code == 200

    assert projects(signed_in) == {"C1": A, "C2": A, "C3": A}
    assert signed_in.delete(declaration("C2")).status_code == 409


def test_an_evidence_plan_sent_before_with_a_declaration_still_holds_for_every_competency(  # noqa: E501
    signed_in: TestClient,
    store: InMemoryStore,
    course: CourseFolder,
    student: OnTheRoster,
) -> None:
    ada = on_the_roster(course, student)
    store.send_evidence_plan(
        ada,
        "C1",
        EvidencePlanPayload(
            text="p", example="e", confirmed=True, declaration=declared_before(A)
        ),
    )

    assert projects(signed_in) == {"C1": A, "C2": A, "C3": A}
    assert panel(signed_in, "C3")["declaration"]["for_every_competency"] is True
    assert signed_in.get(competency("C2")).json()["evidence_project"] == (
        f"https://github.com/{A}"
    )


def test_closing_a_competency_with_a_declaration_changes_only_that_competency(
    signed_in: TestClient, student: OnTheRoster
) -> None:
    declare(signed_in, "C1", A)
    signed_in.post(
        f"{competency('C1')}/self-assessment",
        json={"levels": {"C1.b": {"level": "redo", "link": None}}},
    )
    c1_draft = signed_in.get(competency("C1")).json()["evidence_plan_draft"]
    signed_in.post(
        f"{competency('C2')}/self-assessment",
        json={"levels": {"C2.a": {"level": "redo", "link": None}}},
    )

    closed = signed_in.post(
        f"{competency('C2')}/close",
        json={
            "text": "My plan.",
            "example": "My README.",
            "declaration": {"url": f"https://github.com/{B}", "what_to_read": "All."},
        },
    )

    assert closed.status_code == 200
    assert projects(signed_in) == {"C1": A, "C2": B, "C3": student.evidence_project}
    c1 = signed_in.get(competency("C1")).json()
    assert c1["evidence_project"] == f"https://github.com/{A}"
    assert c1["evidence_plan_draft"] == c1_draft
    assert A in c1_draft
    c2 = signed_in.get(competency("C2")).json()
    assert c2["evidence_project"] == f"https://github.com/{B}"
    assert B in c2["evidence_plan_draft"]


@pytest.mark.parametrize("course", [READS_NOTHING_FIXTURE], ids=["reads-nothing"])
def test_reading_nothing_a_competency_declared_for_no_other_is_not_declared(
    signed_in: TestClient,
    store: InMemoryStore,
    course: CourseFolder,
    student: OnTheRoster,
) -> None:
    declare(signed_in, "C1", A)

    c2 = panel(signed_in, "C2")
    assert (c2["evidence_project"], c2["declaration"]) == (None, None)
    assert "not declared your Evidence Project" in c2["unavailable"]
    assert panel(signed_in, "C1")["evidence_project"] == A

    upstreams = {name: g.upstream for name, g in course.course.groups.items()}
    found = evidence_projects([on_the_roster(course, student)], store, upstreams)
    assert found.not_declared == {student.github_login: ["C2", "C3"]}
    assert found.read_for == {(student.github_login, A): ["C1"]}
