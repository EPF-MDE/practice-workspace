from __future__ import annotations

import pytest
from courses_under_test import READS_NOTHING_FIXTURE, OnTheRoster
from fastapi.testclient import TestClient

from app.store import InMemoryStore

DECLARATION = "/api/competencies/C2/evidence-project/declaration"
C1 = "/api/competencies/C1"
C2 = "/api/competencies/C2"
LEFT_EMPTY = {"url": "  ", "what_to_read": "Branch c1, folder api/."}


def test_an_empty_address_declares_the_project_the_roster_names(
    signed_in: TestClient, student: OnTheRoster
) -> None:
    declared = signed_in.post(DECLARATION, json=LEFT_EMPTY)

    assert declared.status_code == 200
    assert declared.json()["url"] == f"https://github.com/{student.evidence_project}"
    assert declared.json()["declares_roster_evidence_project"] is True
    panel = signed_in.get(f"{C2}/evidence-panel").json()
    assert panel["evidence_project"] == student.evidence_project
    assert panel["declaration"]["what_to_read"] == LEFT_EMPTY["what_to_read"]


def test_the_closing_step_declares_the_roster_project_when_the_address_is_empty(
    signed_in: TestClient, student: OnTheRoster
) -> None:
    signed_in.post(
        f"{C1}/self-assessment",
        json={"levels": {"C1.a": {"level": "understand", "link": None}}},
    )

    closed = signed_in.post(
        f"{C1}/close",
        json={"text": "My plan.", "example": "My README.", "declaration": LEFT_EMPTY},
    )

    assert closed.status_code == 200
    panel = signed_in.get(f"{C1}/evidence-panel").json()
    assert panel["declaration"]["repository"] == student.evidence_project
    assert panel["declaration"]["what_to_read"] == LEFT_EMPTY["what_to_read"]


def test_an_empty_address_without_a_note_is_still_refused(
    signed_in: TestClient, store: InMemoryStore
) -> None:
    before = store.writes

    sent = {"url": "", "what_to_read": " "}

    assert signed_in.post(DECLARATION, json=sent).status_code == 422
    assert store.writes == before


@pytest.mark.parametrize("course", [READS_NOTHING_FIXTURE], ids=["reads-nothing"])
def test_a_course_reading_nothing_until_declared_refuses_an_empty_address(
    signed_in: TestClient, store: InMemoryStore
) -> None:
    before = store.writes

    refused = signed_in.post(DECLARATION, json=LEFT_EMPTY)

    assert refused.status_code == 422
    assert "address" in refused.json()["detail"]
    assert store.writes == before
