import logging
from typing import Any

import posthog
import pytest
from conftest import sign_in
from courses_under_test import OnTheRoster
from fastapi.testclient import TestClient

from app.auth import FakeIdentity
from app.evidence_panel import FakeAccessCheck, OfflineRepositoryReading
from app.main import create_app
from app.repository_reading import RepositoryReading, StudentToRead
from app.repository_reading.github import GitHubError
from app.settings import Settings
from app.store import InMemoryStore


class FakePostHog(posthog.Posthog):
    def __init__(self) -> None:
        super().__init__("fake-token", host="http://posthog.invalid", sync_mode=True)
        self.exceptions: list[dict[str, Any]] = []

    def capture(self, event: str, **kwargs: Any) -> str:
        assert event == "$exception"
        self.exceptions.append(kwargs)
        return "captured"


class Down(OfflineRepositoryReading):
    def read(self, student: StudentToRead) -> RepositoryReading:
        raise GitHubError("GET repos/someone/project: 502", 502)

    refresh = read
    stored = read


def app_sending_to(
    posthog_client: FakePostHog, test_settings: Settings, store: InMemoryStore
) -> TestClient:
    return TestClient(
        create_app(
            settings=test_settings.model_copy(update={"error_check_key": "k"}),
            identity=FakeIdentity(),
            store=store,
            repository_reading=Down(),
            access_check=FakeAccessCheck(),
            posthog_client=posthog_client,
        )
    )


def test_a_caught_exception_reaches_error_tracking_with_the_requests_identity(
    test_settings: Settings, store: InMemoryStore, student: OnTheRoster
) -> None:
    sent_to = FakePostHog()
    with app_sending_to(sent_to, test_settings, store) as client:
        sign_in(client, student.github_id)

        panel = client.get("/api/competencies/C1/evidence-panel")

    assert panel.status_code == 200
    (captured,) = sent_to.exceptions
    assert captured["distinct_id"] == str(student.github_id)
    (exception,) = captured["properties"]["$exception_list"]
    assert exception["type"] == "GitHubError"


def test_an_uncaught_exception_is_sent_once_though_the_server_logs_it_too(
    test_settings: Settings, store: InMemoryStore
) -> None:
    sent_to = FakePostHog()
    with app_sending_to(sent_to, test_settings, store) as client:
        with pytest.raises(RuntimeError) as raised:
            client.get("/api/health/error", params={"key": "k"})
        logging.getLogger("uvicorn.error").error(
            "Exception in ASGI application", exc_info=raised.value
        )

    assert len(sent_to.exceptions) == 1
