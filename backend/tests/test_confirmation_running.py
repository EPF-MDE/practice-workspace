from __future__ import annotations

import threading
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from typing import Any

import httpx
from conftest import MakeClient, c1_levels, sign_in
from courses_under_test import CourseFolder, OnTheRoster
from fastapi.testclient import TestClient

from app.evidence_panel import FakeAccessCheck, OfflineRepositoryReading
from app.repository_reading import RepositoryReading, StudentToRead
from app.roster import Student
from app.store import EvidencePlanPayload, InMemoryStore, StoreUnavailable

C1 = "/api/competencies/C1"
C2 = "/api/competencies/C2"
BAKERY = {"url": "https://github.com/ada/bakery", "what_to_read": "README"}
PLAN = {"text": "My plan.", "example": "My README.", "declaration": BAKERY}


class FirstReadingHeld(OfflineRepositoryReading):
    def __init__(self) -> None:
        super().__init__()
        self.reached = threading.Event()
        self.released = threading.Event()
        self._first = True
        self._lock = threading.Lock()

    def stored(self, student: StudentToRead) -> RepositoryReading | None:
        with self._lock:
            first, self._first = self._first, False
        if first:
            self.reached.set()
            assert self.released.wait(10)
        return super().stored(student)


class FailingStore(InMemoryStore):
    def send_evidence_plan(
        self, student: Student, competency: str, plan: EvidencePlanPayload
    ) -> Any:
        raise StoreUnavailable("GitHub did not answer")


def _assessed(client: TestClient, student: OnTheRoster) -> TestClient:
    sign_in(client, student.github_id)
    client.post(f"{C1}/self-assessment", json=c1_levels(a="understand"))
    client.post(
        f"{C2}/self-assessment",
        json={"levels": {"C2.a": {"level": "understand", "link": None}}},
    )
    return client


@contextmanager
def _one_close_running(
    make_client: MakeClient, student: OnTheRoster
) -> Iterator[tuple[TestClient, Future[httpx.Response]]]:
    reading = FirstReadingHeld()
    client = _assessed(
        make_client(repository_reading=reading, access_check=FakeAccessCheck()),
        student,
    )
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(client.post, f"{C1}/close", json=PLAN)
        try:
            assert reading.reached.wait(10)
            yield client, first
        finally:
            reading.released.set()


def test_a_second_close_while_one_runs_is_refused_and_one_plan_is_stored(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    with _one_close_running(make_client, student) as (client, first):
        second = client.post(f"{C1}/close", json=PLAN)

        assert second.status_code == 409
        assert client.get(C1).json()["confirmation"]["state"] == "running"
    assert first.result().status_code == 200

    page = client.get(C1).json()
    assert page["confirmation"] is None
    assert page["evidence_plan"]["confirmed"] is True
    assert len(page["evidence_plan"]["history"]) == 1


def test_a_close_for_another_competency_or_student_runs_meanwhile(
    make_client: MakeClient, student: OnTheRoster, course: CourseFolder
) -> None:
    with _one_close_running(make_client, student) as (client, first):
        other_competency = client.post(f"{C2}/close", json=PLAN)
        another = _assessed(TestClient(client.app), course.another)
        other_student = another.post(f"{C1}/close", json=PLAN)

        assert other_competency.status_code == 200
        assert other_student.status_code == 200
        assert another.get(C1).json()["confirmation"] is None
    assert first.result().status_code == 200


def test_a_close_the_store_failed_reads_failed_with_a_message(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    client = _assessed(
        make_client(store=FailingStore(), access_check=FakeAccessCheck()), student
    )

    assert client.post(f"{C1}/close", json=PLAN).status_code == 503

    confirmation = client.get(C1).json()["confirmation"]
    assert confirmation["state"] == "failed"
    assert confirmation["message"]


def test_a_refused_close_reads_failed_with_the_refusals_message(
    signed_in: TestClient,
) -> None:
    signed_in.post(f"{C1}/self-assessment", json=c1_levels(a="understand"))
    refused = signed_in.post(f"{C1}/close", json={**PLAN, "example": " "})

    assert refused.status_code == 422
    assert signed_in.get(C1).json()["confirmation"] == {
        "state": "failed",
        "message": refused.json()["detail"],
    }

    assert signed_in.post(f"{C1}/close", json=PLAN).status_code == 200
    page = signed_in.get(C1).json()
    assert page["confirmation"] is None
    assert page["evidence_plan"]["confirmed"] is True


def test_a_close_never_started_reads_no_confirmation(signed_in: TestClient) -> None:
    assert signed_in.get(C1).json()["confirmation"] is None
