from __future__ import annotations

import httpx
import pytest
from conftest import CountedReading, MakeClient, sign_in
from courses_under_test import OnTheRoster

from app.evidence_panel import FakeAccessCheck

C1 = "/api/competencies/C1"
SHARED_FOLDER = {"url": "https://drive.example/folder", "what_to_read": "index.md"}


def test_the_instance_never_opens_another_link_nor_asks_the_repository_reading_for_it(
    make_client: MakeClient, student: OnTheRoster, monkeypatch: pytest.MonkeyPatch
) -> None:
    requested: list[str] = []

    def record(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(404)

    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda _, request: record(request)
    )
    reading = CountedReading()
    access = FakeAccessCheck()
    client = make_client(
        repository_reading=reading,
        access_check=access,
    )
    sign_in(client, student.github_id)
    link = SHARED_FOLDER["url"]

    answers = [
        client.post(f"{C1}/evidence-project/check", json={"url": link}),
        client.post(f"{C1}/evidence-project/declaration", json=SHARED_FOLDER),
        client.get(f"{C1}/evidence-panel"),
        client.post(f"{C1}/evidence-panel/refresh"),
        client.post(
            f"{C1}/self-assessment",
            json={"levels": {"C1.a": {"level": "done", "link": link}}},
        ),
        client.post(
            f"{C1}/close",
            json={"text": "p", "example": "e", "declaration": SHARED_FOLDER},
        ),
        client.get(C1),
    ]

    assert [a.status_code for a in answers] == [200] * len(answers)
    assert requested == []
    assert access.checked == []
    assert reading.asked == []
    assert reading.refreshes == 0
