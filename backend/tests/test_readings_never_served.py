import pytest
from conftest import MakeClient, sign_in
from courses_under_test import EVERY_FIXTURE, CourseFolder

from app.content import ReadingName
from app.evidence_panel import FakeAccessCheck, OfflineRepositoryReading

WRITTEN_IN_THE_FIXTURES = (
    "reading=",
    "FIXTURE-JOB",
    "FIXTURE-DEPLOY",
    "FIXTURE-TESTS",
    "FIXTURE-TOOL",
    "FIXTURE-STAGING",
    "FIXTURE-PRODUCTION",
)


@pytest.mark.parametrize(
    "course", EVERY_FIXTURE, ids=[c.name for c in EVERY_FIXTURE], indirect=True
)
def test_no_student_response_holds_a_readings_name_or_parameters(
    make_client: MakeClient, course: CourseFolder
) -> None:
    client = make_client(
        repository_reading=OfflineRepositoryReading(), access_check=FakeAccessCheck()
    )
    served: list[str] = []
    for student in course.one_per_group:
        sign_in(client, student.github_id)
        served += [client.get("/api/course").text, client.get("/api/me").text]
        for competency in course.course.competencies:
            served += [
                client.get(f"/api/competencies/{competency}").text,
                client.get(f"/api/competencies/{competency}/evidence-panel").text,
            ]

    assert any("JOB-STATEMENT" in text for text in served)
    found = [
        word
        for word in (*WRITTEN_IN_THE_FIXTURES, *ReadingName)
        for text in served
        if word in text
    ]
    assert not found
