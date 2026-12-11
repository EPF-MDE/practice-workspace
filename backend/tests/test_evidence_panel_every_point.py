from __future__ import annotations

from typing import Any

import pytest
from conftest import MakeClient, sign_in
from courses_under_test import OnTheRoster
from fastapi.testclient import TestClient
from test_evidence_panel import reading

from app.evidence_panel import FakeAccessCheck, OfflineRepositoryReading
from app.repository_reading import CompetencyReading

COURSE_POINTS = {
    "C1": ["C1.a", "C1.b", "C1.e"],
    "C2": ["C2.a", "C2.b", "C2.f"],
}
STATUSES = ("found", "received", "nothing_found", "not_visible")


def status_of_each_point(panel: dict[str, Any]) -> dict[str, str]:
    return {line["point"]: status for status in STATUSES for line in panel[status]}


def panel_of(
    make_client: MakeClient, student: OnTheRoster, competency: str, **kw: Any
) -> dict[str, Any]:
    repositories = OfflineRepositoryReading()
    found = reading(student, empty=kw.get("empty", False))
    if kw.get("no_entry"):
        found.competencies[competency] = CompetencyReading(competency, [], [], [])
    repositories.put(found)
    client: TestClient = make_client(
        repository_reading=repositories, access_check=FakeAccessCheck()
    )
    sign_in(client, student.github_id)
    panel: dict[str, Any] = client.get(
        f"/api/competencies/{competency}/evidence-panel"
    ).json()
    return panel


@pytest.mark.parametrize("empty", [False, True])
def test_every_c1_point_has_a_reading_status(
    make_client: MakeClient, student: OnTheRoster, empty: bool
) -> None:
    c1 = panel_of(make_client, student, "C1", empty=empty)

    statuses = status_of_each_point(c1)

    assert [p for p in COURSE_POINTS["C1"] if p not in statuses] == []


def test_each_c1_point_points_at_the_changed_files_and_is_not_judged(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    c1 = panel_of(make_client, student, "C1")

    by_point = {line["point"]: line for line in c1["not_visible"]}

    for point in COURSE_POINTS["C1"]:
        assert "1 branch or pull request" in by_point[point]["text"]
        assert "does not judge" in by_point[point]["text"]
    assert by_point["C1.b"]["statement"] is not None
    assert [f["point"] for f in c1["found"]] == ["C1"]
    assert "does not judge them" in c1["not_judged"]


def test_c1_points_on_an_empty_reading_say_nothing_changed_yet(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    c1 = panel_of(make_client, student, "C1", empty=True)

    texts = {line["point"]: line["text"] for line in c1["not_visible"]}

    assert all("No branch or pull request" in texts[p] for p in COURSE_POINTS["C1"])


def test_a_point_the_reading_has_no_entry_for_still_gets_a_status(
    make_client: MakeClient, student: OnTheRoster
) -> None:
    c2 = panel_of(make_client, student, "C2", no_entry=True)

    statuses = status_of_each_point(c2)

    assert {p: statuses.get(p) for p in COURSE_POINTS["C2"]} == {
        p: "not_visible" for p in COURSE_POINTS["C2"]
    }
    assert all("Evidence Plan" in line["text"] for line in c2["not_visible"])
