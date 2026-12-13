import html

import pytest
from conftest import MakeClient, sign_in
from courses_under_test import DEMO_COURSE, CourseFolder
from validator_helpers import anchor_lines


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def test_every_point_of_the_demo_course_has_its_banding_anchor() -> None:
    points = {
        p.id
        for c in DEMO_COURSE.course.competencies.values()
        for group in DEMO_COURSE.course.groups
        for p in c.content.for_group(group).points
    }

    assert len(anchor_lines()) >= len(points)


def test_nothing_the_instance_loads_or_serves_holds_a_banding_anchor(
    make_client: MakeClient,
) -> None:
    client = make_client()
    loaded = repr(client.app.state.course)  # type: ignore[attr-defined]
    served = []
    for student in DEMO_COURSE.one_per_group:
        sign_in(client, student.github_id)
        served += [client.get("/api/course").text]
        served += [
            client.get(f"/api/competencies/{c}").text for c in ("C1", "C2", "C3")
        ]

    found = [
        line
        for line in anchor_lines()
        for text in (loaded, *served)
        if line in text or html.escape(line) in text
    ]
    assert not found
