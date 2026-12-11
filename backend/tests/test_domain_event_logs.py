import logging

import pytest
from conftest import MakeClient, c1_levels, sign_in
from courses_under_test import OnTheRoster
from fastapi.testclient import TestClient
from usage_logs import logged

from app.evidence_panel import FakeAccessCheck
from app.repository_reading import RepositoryReading, StudentToRead
from app.repository_reading.github import GitHubError

PAGE = "/api/competencies/C1"


@pytest.fixture(autouse=True)
def info_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app")


def test_a_sent_answer_logs_its_step_and_version_not_its_text(
    signed_in: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    signed_in.post(
        f"{PAGE}/steps/the-number-changes/answer", json={"fields": {"what-moves": "D"}}
    )

    (sent,) = logged(caplog, "answer_sent")
    assert (sent["competency"], sent["step"], sent["version"]) == (
        "C1",
        "the-number-changes",
        1,
    )
    assert "D" not in sent.values()


def test_a_self_assessment_sent_logs_its_version_and_points_rated(
    signed_in: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    signed_in.post(f"{PAGE}/self-assessment", json=c1_levels(a="redo", b="understand"))

    (sent,) = logged(caplog, "self_assessment_sent")
    assert (sent["competency"], sent["version"], sent["points"]) == ("C1", 1, 2)


def test_an_evidence_plan_drafted_then_confirmed_is_logged_each_time(
    signed_in: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    signed_in.post(f"{PAGE}/self-assessment", json=c1_levels(a="understand"))
    signed_in.post(f"{PAGE}/evidence-plan/draft", json=c1_levels(a="understand"))
    signed_in.post(f"{PAGE}/close", json={"text": "My plan.", "example": "x"})

    (drafted,) = logged(caplog, "evidence_plan_drafted")
    assert (drafted["competency"], drafted["points"]) == ("C1", 1)
    (confirmed,) = logged(caplog, "evidence_plan_confirmed")
    assert (confirmed["competency"], confirmed["version"]) == ("C1", 1)


def test_a_repository_reading_that_fails_logs_the_github_answer(
    make_client: MakeClient, student: OnTheRoster, caplog: pytest.LogCaptureFixture
) -> None:
    class Down:
        def read(self, student: StudentToRead) -> RepositoryReading:
            raise GitHubError("GET repos/someone/project: 502", 502)

        refresh = read

    client = make_client(repository_reading=Down(), access_check=FakeAccessCheck())
    sign_in(client, student.github_id)

    client.get(f"{PAGE}/evidence-panel")

    (failed,) = [
        vars(r)
        for r in caplog.records
        if getattr(r, "event", None) == "repository_reading_failed"
    ]
    assert failed["competency"] == "C1"
    assert failed["error"] == "GitHubError"
    assert failed["github_status"] == 502
