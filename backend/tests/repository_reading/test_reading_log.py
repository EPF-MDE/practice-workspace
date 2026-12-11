import logging

import pytest
from usage_logs import logged

from app.repository_reading.github import GitHubError

from .conftest import Recorded


@pytest.fixture(autouse=True)
def info_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app")


def test_a_finished_reading_logs_its_duration_and_github_calls(
    recorded: type[Recorded], caplog: pytest.LogCaptureFixture
) -> None:
    r = recorded("placeholder-email")
    r.reader.read(r.student)

    (finished,) = logged(caplog, "repository_reading_finished")
    assert finished["github_calls"] == len(r.github.requests)
    assert finished["duration_ms"] >= 0


def test_a_stored_reading_logs_no_new_reading(
    recorded: type[Recorded], caplog: pytest.LogCaptureFixture
) -> None:
    r = recorded("placeholder-email")
    r.reader.read(r.student)
    caplog.clear()

    r.reader.read(r.student)

    assert logged(caplog, "repository_reading_finished") == []


def test_a_reading_github_refuses_logs_no_finished_reading(
    recorded: type[Recorded], caplog: pytest.LogCaptureFixture
) -> None:
    r = recorded("placeholder-email")
    r.github.set(f"repos/{r.student.evidence_project}", 404, None)

    with pytest.raises(GitHubError):
        r.reader.read(r.student)

    assert logged(caplog, "repository_reading_finished") == []
