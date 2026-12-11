from __future__ import annotations

import threading
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

import httpx
import pytest
from conftest import MakeClient, c1_levels, sign_in
from courses_under_test import CourseFolder, OnTheRoster
from fastapi.testclient import TestClient

from app.evidence_panel import FakeAccessCheck, OfflineRepositoryReading
from app.repository_reading import RepositoryReading, StudentToRead
from app.store import InMemoryStore, StoreUnavailable

BAKERY = {"url": "https://github.com/ada/bakery", "what_to_read": "README"}
PLAN = {"text": "My plan.", "example": "My README.", "declaration": BAKERY}


class HeldReading(OfflineRepositoryReading):
    def __init__(self) -> None:
        super().__init__()
        self.held = threading.Event()
        self.release = threading.Event()
        self._first = True
        self._lock = threading.Lock()

    def stored(self, student: StudentToRead) -> RepositoryReading | None:
        with self._lock:
            hold, self._first = self._first, False
        if hold:
            self.held.set()
            assert self.release.wait(5)
        return super().stored(student)


class UnavailableStore(InMemoryStore):
    def send_evidence_plan(self, *sent: Any) -> Any:
        raise StoreUnavailable("GitHub did not answer")


def page(client: TestClient, competency: str = "C1") -> dict[str, Any]:
    response: dict[str, Any] = client.get(f"/api/competencies/{competency}").json()
    return response


def close(client: TestClient, competency: str = "C1") -> httpx.Response:
    response: httpx.Response = client.post(
        f"/api/competencies/{competency}/close", json=PLAN
    )
    return response


def assessed(client: TestClient, student: OnTheRoster) -> TestClient:
    sign_in(client, student.github_id)
    client.post("/api/competencies/C1/self-assessment", json=c1_levels(a="understand"))
    return client


@pytest.fixture
def reading() -> HeldReading:
    return HeldReading()


@pytest.fixture
def held(
    make_client: MakeClient, student: OnTheRoster, reading: HeldReading
) -> tuple[TestClient, Future[httpx.Response]]:
    client = assessed(
        make_client(repository_reading=reading, access_check=FakeAccessCheck()),
        student,
    )
    first = ThreadPoolExecutor(1).submit(close, client)
    assert reading.held.wait(5)
    return client, first


def test_a_second_confirmation_while_one_runs_is_refused_and_one_version_is_stored(
    held: tuple[TestClient, Future[httpx.Response]], reading: HeldReading
) -> None:
    client, first = held

    second = close(client)
    reading.release.set()

    assert second.status_code == 409
    assert "already running" in second.json()["detail"]
    assert first.result(5).status_code == 200
    plan = page(client)["evidence_plan"]
    assert (plan["confirmed"], plan["version"]) == (True, 1)


def test_the_page_reads_a_confirmation_running_then_none_once_the_plan_is_stored(
    held: tuple[TestClient, Future[httpx.Response]], reading: HeldReading
) -> None:
    client, first = held

    running = page(client)
    reading.release.set()
    first.result(5)
    done = page(client)

    assert running["confirmation"] == {"state": "running", "message": None}
    assert running["evidence_plan"] is None
    assert done["confirmation"] == {"state": "none", "message": None}
    assert done["evidence_plan"]["confirmed"] is True


def test_another_students_confirmation_runs_meanwhile(
    held: tuple[TestClient, Future[httpx.Response]],
    reading: HeldReading,
    course: CourseFolder,
) -> None:
    client, first = held
    other = assessed(TestClient(client.app), course.another)

    closed = close(other)
    reading.release.set()
    first.result(5)

    assert closed.status_code == 200
    assert page(other)["evidence_plan"]["confirmed"] is True


def test_a_confirmation_of_another_competency_runs_meanwhile(
    held: tuple[TestClient, Future[httpx.Response]], reading: HeldReading
) -> None:
    client, first = held
    client.post(
        "/api/competencies/C2/self-assessment",
        json={"levels": {"C2.a": {"level": "understand", "link": None}}},
    )

    closed = close(client, "C2")
    reading.release.set()
    first.result(5)

    assert closed.status_code == 200
    assert page(client, "C2")["evidence_plan"]["confirmed"] is True


def test_a_confirmation_refused_reads_failed_with_its_message_until_one_succeeds(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    client = assessed(
        make_client(
            repository_reading=OfflineRepositoryReading(),
            access_check=FakeAccessCheck(),
        ),
        student,
    )

    refused = client.post(
        "/api/competencies/C1/close", json={**PLAN, "example": " "}
    ).json()["detail"]
    failed = page(client)["confirmation"]
    close(client)

    assert failed == {"state": "failed", "message": refused}
    assert page(client)["confirmation"] == {"state": "none", "message": None}


def test_a_confirmation_the_store_failed_reads_failed_with_a_message_to_try_again(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    client = assessed(
        make_client(
            store=UnavailableStore(),
            repository_reading=OfflineRepositoryReading(),
            access_check=FakeAccessCheck(),
        ),
        student,
    )

    assert close(client).status_code == 503

    confirmation = page(client)["confirmation"]
    assert confirmation["state"] == "failed"
    assert "try again" in confirmation["message"]
