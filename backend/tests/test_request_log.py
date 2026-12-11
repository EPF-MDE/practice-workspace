import logging

import pytest
from conftest import sign_in
from courses_under_test import OnTheRoster
from fastapi.testclient import TestClient
from usage_logs import logged


@pytest.fixture(autouse=True)
def info_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app")


def test_an_api_request_logs_its_route_status_duration_and_login(
    client: TestClient, student: OnTheRoster, caplog: pytest.LogCaptureFixture
) -> None:
    sign_in(client, student.github_id)
    caplog.clear()

    client.get("/api/competencies/C1")

    (request,) = logged(caplog, "request")
    assert request["method"] == "GET"
    assert request["route"] == "/api/competencies/{competency}"
    assert request["status"] == 200
    assert request["duration_ms"] >= 0
    assert request["login"] == student.github_login


def test_a_request_refused_before_sign_in_is_logged_without_a_login(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    client.get("/api/competencies/C1")

    (request,) = logged(caplog, "request")
    assert request["status"] == 401
    assert request["login"] is None


def test_health_checks_and_unknown_paths_log_no_request(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    client.get("/api/health")
    client.get("/assets/index.js")

    assert logged(caplog, "request") == []
