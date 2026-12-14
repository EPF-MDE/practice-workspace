from pathlib import Path

import pytest
from conftest import MakeClient, sign_in, store_on
from courses_under_test import DEMO_COURSE, CourseFolder
from fake_github import FakeGitHub
from fake_records_in_the_store import post_the_fake_records
from fastapi.testclient import TestClient

from app.evidence_panel import FakeAccessCheck, OfflineRepositoryReading
from app.evidence_reading import (
    CompetencyRecord,
    EvidenceReading,
    EvidenceRecord,
    NoRecord,
    NothingToRead,
    ProvisionalBand,
    Reading,
    RecordFiles,
    Standing,
    Verification,
)
from app.settings import Settings

FAKE_RECORDS = Path(__file__).parent / "fixtures" / "evidence-records"
FICTIONAL_STUDENTS = [
    "ida-willow",
    "margaret-willow",
    "grace-cedar",
    "alan-willow",
    "katherine-cedar",
    "hedy-cedar",
    "mary-cedar",
]
DEMO_POINT_BANDS = {
    "C1": {"C1.a": "Basic", "C1.b": "Solid", "C1.c": "Solid", "C1.d": "Outstanding"},
    "C2": {"C2.a": "Basic", "C2.b": "Solid", "C2.c": "Outstanding"},
    "C3": {"C3.a": "Basic", "C3.b": "Solid", "C3.c": "Outstanding"},
}
DEMO_POINTS = {c: list(points) for c, points in DEMO_POINT_BANDS.items()}
FALLBACK_BRANCH_PREFIX = "course-2026-fallback-"


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture(params=["fake", "the Store's"])
def client(
    request: pytest.FixtureRequest, make_client: MakeClient, test_settings: Settings
) -> TestClient:
    if request.param == "fake":
        return make_client()
    store = store_on(FakeGitHub())
    post_the_fake_records(store)
    return make_client(
        settings=test_settings.model_copy(update={"store": "github"}), store=store
    )


@pytest.fixture
def evidence_reading(client: TestClient) -> EvidenceReading:
    reading: EvidenceReading = client.app.state.evidence_reading  # type: ignore[attr-defined]
    return reading


@pytest.fixture
def scale(client: TestClient) -> list[str]:
    return [level["id"] for level in client.get("/api/course").json()["scale"]]


def record_of(evidence_reading: EvidenceReading, login: str) -> EvidenceRecord:
    found = evidence_reading.record(login)
    assert isinstance(found, EvidenceRecord)
    return found


def levels(record: EvidenceRecord) -> list[str]:
    return [p.reading_day_level for c in record.competencies for p in c.points]


def band_by_the_rule(competency: CompetencyRecord, scale: list[str]) -> ProvisionalBand:
    bands = DEMO_POINT_BANDS[competency.competency]
    rank = {p.point: scale.index(p.reading_day_level) for p in competency.points}
    top, but_one = len(scale) - 1, max(len(scale) - 2, 0)

    def ranks(band: str) -> list[int]:
        return [rank[p] for p, b in bands.items() if b == band]

    solid = all(r >= but_one for r in ranks("Solid")) and top in ranks("Solid")
    basic = ranks("Basic")[0] > 0
    if solid and not basic:
        return ProvisionalBand.SOLID_TO_BE_JUSTIFIED
    if solid and ranks("Outstanding")[0] >= but_one:
        return ProvisionalBand.OUTSTANDING
    if solid:
        return ProvisionalBand.SOLID
    if basic:
        return ProvisionalBand.BASIC
    if any(rank.values()):
        return ProvisionalBand.NEEDS_WORK
    return ProvisionalBand.RESIT_NOT_EVALUABLE


def what_only_the_record_says(record: Reading) -> list[str]:
    if not isinstance(record, EvidenceRecord):
        return []
    points = [p for c in record.competencies for p in c.points]
    return [text for p in points for text in (p.reason, p.not_seen) if text]


@pytest.mark.parametrize("login", FICTIONAL_STUDENTS[:-1])
def test_a_record_rates_every_point_of_the_course_on_its_scale(
    evidence_reading: EvidenceReading, scale: list[str], login: str
) -> None:
    record = record_of(evidence_reading, login)

    assert {
        c.competency: [p.point for p in c.points] for c in record.competencies
    } == DEMO_POINTS
    assert set(levels(record)) <= set(scale)
    assert all(p.reason for c in record.competencies for p in c.points)
    assert [c.provisional_band for c in record.competencies] == [
        band_by_the_rule(c, scale) for c in record.competencies
    ]


@pytest.mark.parametrize("login", FICTIONAL_STUDENTS[:-1])
def test_a_proven_point_is_above_the_lowest_level_with_a_fact_of_the_students_own(
    evidence_reading: EvidenceReading, scale: list[str], login: str
) -> None:
    record = record_of(evidence_reading, login)
    proven = [
        p
        for c in record.competencies
        for p in c.points
        if p.verification == Verification.PROVEN
    ]

    assert all(p.reading_day_level != scale[0] for p in proven)
    assert all(any(f.students_own for f in p.facts) for p in proven)


def test_an_empty_evidence_project_puts_every_point_at_the_lowest_level(
    evidence_reading: EvidenceReading, scale: list[str]
) -> None:
    record = record_of(evidence_reading, "ida-willow")

    assert set(levels(record)) == {scale[0]}
    assert {c.provisional_band for c in record.competencies} == {
        ProvisionalBand.RESIT_NOT_EVALUABLE
    }


def test_every_point_at_the_top_level_is_proven_with_a_link_and_validated(
    evidence_reading: EvidenceReading, scale: list[str]
) -> None:
    record = record_of(evidence_reading, "margaret-willow")
    points = [p for c in record.competencies for p in c.points]

    assert set(levels(record)) == {scale[-1]}
    assert {p.verification for p in points} == {Verification.PROVEN}
    assert all(f.link and f.students_own for p in points for f in p.facts)
    assert record.standing == Standing.VALIDATED


def test_a_mixed_student_has_points_declared_and_not_verified(
    evidence_reading: EvidenceReading, scale: list[str]
) -> None:
    record = record_of(evidence_reading, "grace-cedar")
    points = [p for c in record.competencies for p in c.points]

    assert len(set(levels(record))) == len(scale)
    assert {p.verification for p in points} == set(Verification)
    assert record.competency("C3").point("C3.a").not_seen
    assert record.standing == Standing.PROPOSED


def test_work_on_a_fallback_branch_is_credited_to_it_and_not_at_the_top(
    evidence_reading: EvidenceReading, scale: list[str]
) -> None:
    record = record_of(evidence_reading, "alan-willow")
    on_the_branch = [
        p
        for c in record.competencies
        for p in c.points
        if any(f.credited_to.startswith(FALLBACK_BRANCH_PREFIX) for f in p.facts)
    ]

    assert on_the_branch
    assert all(p.reading_day_level != scale[-1] for p in on_the_branch)


def test_solid_with_the_basic_point_at_the_lowest_level_is_to_be_justified(
    evidence_reading: EvidenceReading, scale: list[str]
) -> None:
    c1 = record_of(evidence_reading, "katherine-cedar").competency("C1")

    assert c1.provisional_band == ProvisionalBand.SOLID_TO_BE_JUSTIFIED
    assert c1.point("C1.a").reading_day_level == scale[0]


def test_a_fact_from_a_copied_reading_carries_its_file_and_its_minute_in_a_video(
    evidence_reading: EvidenceReading, scale: list[str]
) -> None:
    record = record_of(evidence_reading, "hedy-cedar")
    facts = [f for c in record.competencies for p in c.points for f in p.facts]

    assert facts
    assert all(f.link and f.file for f in facts)
    assert ("talk/redraw.mp4", 12) in [(f.file, f.minute) for f in facts]
    assert ("report.pdf", None) in [(f.file, f.minute) for f in facts]


def test_a_fact_of_a_repository_carries_its_link_and_no_file(
    evidence_reading: EvidenceReading,
) -> None:
    record = record_of(evidence_reading, "margaret-willow")
    facts = [f for c in record.competencies for p in c.points for f in p.facts]

    assert all(f.link and f.file is None and f.minute is None for f in facts)


def test_a_point_or_competency_the_record_lacks_is_a_key_error(
    evidence_reading: EvidenceReading,
) -> None:
    record = record_of(evidence_reading, "grace-cedar")

    with pytest.raises(KeyError):
        record.competency("C9")
    with pytest.raises(KeyError):
        record.competency("C1").point("C1.z")


def test_a_student_with_nothing_to_read_is_told_apart_from_one_with_no_record(
    evidence_reading: EvidenceReading,
) -> None:
    assert evidence_reading.record("mary-cedar") == NothingToRead(
        login="mary-cedar", standing=Standing.PROPOSED
    )
    assert evidence_reading.record("ada-willow") == NoRecord(login="ada-willow")


def _not_seen_or_not(reading: Reading) -> Reading:
    if not isinstance(reading, EvidenceRecord):
        return reading
    return reading.model_copy(
        update={
            "competencies": [
                c.model_copy(
                    update={
                        "points": [
                            p.model_copy(update={"not_seen": bool(p.not_seen)})
                            for p in c.points
                        ]
                    }
                )
                for c in reading.competencies
            ]
        }
    )


def test_the_record_gives_the_same_answers_as_the_fake_files(
    evidence_reading: EvidenceReading,
) -> None:
    files = RecordFiles(FAKE_RECORDS)

    for login in FICTIONAL_STUDENTS:
        assert _not_seen_or_not(files.record(login)) == _not_seen_or_not(
            evidence_reading.record(login)
        )


def test_an_instance_without_the_fake_has_no_record_and_does_not_fail(
    make_client: MakeClient, test_settings: Settings
) -> None:
    client = make_client(
        settings=test_settings.model_copy(update={"repository_reading": "github"}),
        repository_reading=OfflineRepositoryReading(),
        access_check=FakeAccessCheck(),
    )
    reading: EvidenceReading = client.app.state.evidence_reading  # type: ignore[attr-defined]

    for login in FICTIONAL_STUDENTS:
        assert reading.record(login) == NoRecord(login=login)


def test_a_login_outside_the_folder_has_no_record(
    evidence_reading: EvidenceReading,
) -> None:
    assert evidence_reading.record("../mary-cedar") == NoRecord(login="../mary-cedar")


@pytest.mark.parametrize("login", FICTIONAL_STUDENTS)
def test_no_student_response_holds_any_of_their_record(
    client: TestClient, evidence_reading: EvidenceReading, login: str
) -> None:
    student = next(s for s in DEMO_COURSE.students if s.github_login == login)
    sign_in(client, student.github_id)
    texts = what_only_the_record_says(evidence_reading.record(login))
    responses = [
        client.get("/api/me"),
        client.get("/api/course"),
        client.get("/api/eval/session"),
    ]
    for competency in DEMO_POINTS:
        responses.append(client.get(f"/api/competencies/{competency}"))
        responses.append(client.get(f"/api/competencies/{competency}/evidence-panel"))

    assert all(r.status_code == 200 for r in responses)
    for response in responses:
        assert not any(text in response.text for text in texts)
        assert "reading_day_level" not in response.text
        assert "provisional_band" not in response.text
        assert ProvisionalBand.SOLID_TO_BE_JUSTIFIED not in response.text
