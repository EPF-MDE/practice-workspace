import shutil
from datetime import datetime
from pathlib import Path

from conftest import MakeClient, sign_in
from courses_under_test import TWO_GROUP_FIXTURE, on_the_two_group_fixture
from fastapi.testclient import TestClient

from app.evidence_panel import FakeAccessCheck
from app.settings import Settings

from .roster_on_github import ADA, AFTER, BEFORE, RosterOnGitHub

pytestmark = on_the_two_group_fixture

PANEL = "/api/competencies/C2/evidence-panel"
NAMED = "reading=job-present job=FIXTURE-JOB"


def course_naming(tmp_path: Path, reading: str) -> Path:
    folder = tmp_path / "course"
    shutil.copytree(TWO_GROUP_FIXTURE.folder, folder)
    c2 = folder / "c2.md"
    text = c2.read_text(encoding="utf-8")
    assert NAMED in text
    c2.write_text(text.replace(NAMED, reading), encoding="utf-8")
    return folder


def signed_in(
    make_client: MakeClient,
    test_settings: Settings,
    roster: RosterOnGitHub,
    folder: Path,
) -> TestClient:
    client = make_client(
        settings=test_settings.model_copy(update={"course_folder": str(folder)}),
        repository_reading=roster.the_instances_reader(),
        access_check=FakeAccessCheck(),
        clock=lambda: roster.clock.at,
    )
    sign_in(client, ADA.github_id)
    return client


def asked_after_the_panel(client: TestClient, roster: RosterOnGitHub) -> list[str]:
    before = len(roster.requests)
    assert client.get(PANEL).status_code == 200
    return roster.requests[before:]


def read_by_the_instructor_at(at: datetime) -> RosterOnGitHub:
    roster = RosterOnGitHub(at, [ADA])
    assert roster.read_repositories() == 0
    return roster


def test_a_panel_on_the_course_folder_it_was_read_for_reads_nothing_again(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    roster = read_by_the_instructor_at(BEFORE)
    client = signed_in(
        make_client, test_settings, roster, course_naming(tmp_path, NAMED)
    )

    assert asked_after_the_panel(client, roster) == []


def test_a_point_whose_parameter_changed_has_the_reading_read_again(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    roster = read_by_the_instructor_at(BEFORE)
    other_job = course_naming(tmp_path, "reading=job-present job=FIXTURE-LINT")
    client = signed_in(make_client, test_settings, roster, other_job)

    assert asked_after_the_panel(client, roster)
    assert asked_after_the_panel(client, roster) == []


def test_after_the_reading_day_a_reading_made_for_other_readings_is_not_read_yet(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    roster = read_by_the_instructor_at(AFTER)
    other_reading = course_naming(tmp_path, "reading=red-then-green")
    client = signed_in(make_client, test_settings, roster, other_reading)
    on_the_same = signed_in(
        make_client, test_settings, roster, course_naming(tmp_path / "same", NAMED)
    )

    panel = client.get(PANEL).json()

    assert panel["unavailable"]
    assert panel["facts_computed_at"] is None
    assert on_the_same.get(PANEL).json()["unavailable"] is None
