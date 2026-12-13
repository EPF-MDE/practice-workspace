import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import store_on
from courses_under_test import TWO_GROUP_FIXTURE
from fake_github import FakeGitHub
from test_posting import FakeClock

from app.course import COMPETENCIES
from app.posting import Connections, Pace, evidence_records, main, post
from app.repository_reading import (
    GitHubWorkspaceData,
    RepositoryReader,
    StudentToRead,
    WorkspaceDataReadings,
)
from app.repository_reading.batch import read_all
from app.repository_reading.recorded import RecordedGitHub
from app.repository_reading.storage import decode, encode, reading_path
from app.roster import Repository, Student
from app.settings import Settings
from app.store import EvidenceRecordPayload, GitHubStore, Standing

COURSE = TWO_GROUP_FIXTURE.course
ROSTER = list(TWO_GROUP_FIXTURE.roster(TWO_GROUP_FIXTURE.roster_csv))
ADA, GRACE, MARGARET = ROSTER[0], ROSTER[1], ROSTER[2]
UPSTREAMS = {name: group.upstream for name, group in COURSE.groups.items()}
FIXTURES = Path(__file__).parent / "fixtures"
RECORDED = Path(__file__).parent / "repository_reading" / "fixtures"
AFTER_THE_READING_DAY = datetime(2030, 7, 5, 9, 0, tzinfo=UTC)
BEFORE_THE_READING_DAY = datetime(2030, 7, 1, 9, 0, tzinfo=UTC)
THE_TOP_LEVEL = COURSE.scale.top.id


@pytest.fixture
def github() -> FakeGitHub:
    found = FakeGitHub()
    found.commit_by_hand("workspace-data", "roster.csv", b"github_login\n")
    return found


def data_on(github: FakeGitHub) -> GitHubWorkspaceData:
    return GitHubWorkspaceData(github.repository, lambda: "t", client=github.client())


def records_on(github: FakeGitHub, roster: list[Student] = ROSTER) -> Any:
    return evidence_records(COURSE, store_on(github), data_on(github), roster)


def to_read(student: Student) -> StudentToRead:
    assert student.evidence_project is not None
    return StudentToRead.for_student(
        student, student.evidence_project, UPSTREAMS[student.group]
    )


def store_reading(
    github: FakeGitHub, student: Student, last_checked_at: datetime
) -> bytes:
    fixture = decode(
        (FIXTURES / "repository-readings" / "alan-willow.json").read_bytes()
    )
    reading = replace(
        fixture, student=to_read(student), last_checked_at=last_checked_at
    )
    github.commit_by_hand(
        "workspace-data", reading_path(reading.student), encode(reading)
    )
    return encode(reading)


def record(
    student: Student,
    standing: str = "proposed",
    band: str = "Basic",
) -> dict[str, Any]:
    return {
        "standing": standing,
        "competencies": [
            {
                "competency": competency,
                "points": [
                    {
                        "point": point.id,
                        "level": THE_TOP_LEVEL,
                        "reason": f"A pull request on {point.id}",
                        "verification": "proven",
                    }
                    for point in COURSE.competencies[competency]
                    .content.for_group(student.group)
                    .points
                ],
                "provisional_band": band,
            }
            for competency in COMPETENCIES
        ],
    }


def write(folder: Path, login: str, content: Any) -> None:
    folder.mkdir(exist_ok=True)
    text = content if isinstance(content, str) else json.dumps(content)
    (folder / f"{login}.json").write_text(text, encoding="utf-8")


def latest(store: GitHubStore, student: Student) -> EvidenceRecordPayload | None:
    found = store.record(student).evidence_record()
    return None if found is None else found.payload


def test_every_record_is_posted_on_its_frozen_readings_and_a_separate_store_reads_it(
    tmp_path: Path, github: FakeGitHub
) -> None:
    stored = store_reading(github, ADA, AFTER_THE_READING_DAY)
    store_reading(github, GRACE, AFTER_THE_READING_DAY)
    write(tmp_path, ADA.github_login, record(ADA))
    write(tmp_path, GRACE.github_login, record(GRACE, "validated", "Solid"))

    report = post(tmp_path, records_on(github), ROSTER, store_on(github))

    assert report.failed == {}
    assert report.done == {
        ADA.github_login: "record version 1 written, proposed, "
        "C1 Basic, C2 Basic, C3 Basic",
        GRACE.github_login: "record version 1 written, validated, "
        "C1 Solid, C2 Solid, C3 Solid",
    }
    separate = store_on(github)
    ada = latest(separate, ADA)
    assert ada is not None
    assert ada.standing == Standing.PROPOSED
    assert [r.repository for r in ada.readings] == [ADA.evidence_project]
    assert separate.frozen_reading(ada.readings[0]) == stored
    assert latest(separate, MARGARET) is None


def _without_c3(content: dict[str, Any]) -> None:
    content["competencies"].pop()


def _with_c9(content: dict[str, Any]) -> None:
    content["competencies"].append({**content["competencies"][0], "competency": "C9"})


def _without_a_point(content: dict[str, Any]) -> None:
    content["competencies"][0]["points"].pop()


def _with_another_point(content: dict[str, Any]) -> None:
    content["competencies"][0]["points"][0]["point"] = "C1.z"


def _first_point(**change: str) -> Any:
    return lambda content: content["competencies"][0]["points"][0].update(change)


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (_without_c3, "Competency C3 missing"),
        (_with_c9, "Competency C9 unknown"),
        (_without_a_point, "in C1, point"),
        (_with_another_point, "; in C1, point C1.z unknown"),
        (_first_point(level="mastered"), "level mastered is not on the Scale"),
        (_first_point(reason="  "), "reason"),
        (
            lambda c: c["competencies"][0].update(provisional_band="Excellent"),
            "provisional_band",
        ),
    ],
    ids=[
        "a-competency-missing",
        "an-unknown-competency",
        "a-point-missing",
        "an-unknown-point",
        "a-level-off-the-scale",
        "an-empty-reason",
        "a-band-the-rule-does-not-give",
    ],
)
def test_a_record_unlike_the_course_is_refused_before_anything_is_written(
    tmp_path: Path, github: FakeGitHub, change: Any, says: str
) -> None:
    store_reading(github, ADA, AFTER_THE_READING_DAY)
    content = record(ADA)
    change(content)
    write(tmp_path, ADA.github_login, content)

    report = post(tmp_path, records_on(github), ROSTER, store_on(github))

    assert report.failed[ADA.github_login].startswith("not a record")
    assert says in report.failed[ADA.github_login]
    assert github.write_requests == 0


def test_a_student_with_no_reading_or_one_checked_before_the_reading_day_is_named(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, GRACE, BEFORE_THE_READING_DAY)
    store_reading(github, MARGARET, AFTER_THE_READING_DAY)
    for student in (ADA, GRACE, MARGARET):
        write(tmp_path, student.github_login, record(student))

    report = post(tmp_path, records_on(github), ROSTER, store_on(github))

    assert list(report.done) == [MARGARET.github_login]
    assert report.failed == {
        ADA.github_login: "ada-willow has no stored reading of ada-willow/lendly",
        GRACE.github_login: "grace-cedar's reading of grace-cedar/skywatch was last "
        "checked on 2030-07-01T09:00:00+00:00, before the Reading Day",
    }
    separate = store_on(github)
    assert latest(separate, ADA) is None
    assert latest(separate, GRACE) is None


def test_a_proposed_record_after_a_validated_one_is_refused_and_says_so(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, ADA, AFTER_THE_READING_DAY)
    write(tmp_path, ADA.github_login, record(ADA, "validated", "Solid"))
    post(tmp_path, records_on(github), ROSTER, store_on(github))
    write(tmp_path, ADA.github_login, record(ADA, "proposed", "Basic"))

    report = post(tmp_path, records_on(github), ROSTER, store_on(github))

    assert report.done == {}
    assert report.failed == {
        ADA.github_login: "ada-willow's record version 1 is validated by the "
        "Instructor: a proposed record does not supersede it"
    }
    written = latest(store_on(github), ADA)
    assert written is not None
    assert written.standing == Standing.VALIDATED


def test_a_later_record_rests_on_the_same_frozen_readings_once_the_reading_changed(
    tmp_path: Path, github: FakeGitHub
) -> None:
    frozen = store_reading(github, ADA, AFTER_THE_READING_DAY)
    write(tmp_path, ADA.github_login, record(ADA))
    post(tmp_path, records_on(github), ROSTER, store_on(github))
    first = latest(store_on(github), ADA)
    store_reading(github, ADA, datetime(2030, 7, 9, tzinfo=UTC))
    write(tmp_path, ADA.github_login, record(ADA, "validated", "Solid"))

    report = post(tmp_path, records_on(github), ROSTER, store_on(github))

    assert report.done[ADA.github_login].startswith("record version 2 written")
    separate = store_on(github)
    validated = latest(separate, ADA)
    assert first is not None
    assert validated is not None
    assert validated.readings == first.readings
    assert separate.frozen_reading(validated.readings[0]) == frozen


def test_a_later_batch_and_instance_refresh_leave_the_frozen_reading_as_it_was(
    tmp_path: Path, github: FakeGitHub
) -> None:
    joan = Student(
        2001, "joan-willow", "Joan Clarke", "Willow", Repository("joan-willow/lendly")
    )
    recorded = RecordedGitHub.load(RECORDED / "claude-author.json.gz")

    def reader(now: datetime) -> RepositoryReader:
        return RepositoryReader(
            recorded, WorkspaceDataReadings(data_on(github)), now=lambda: now
        )

    read_all([to_read(joan)], reader(AFTER_THE_READING_DAY))
    write(tmp_path, joan.github_login, record(joan))
    post(tmp_path, records_on(github, [joan]), [joan], store_on(github))
    written = latest(store_on(github), joan)
    assert written is not None
    frozen = store_on(github).frozen_reading(written.readings[0])
    assert frozen is not None
    read_commits = decode(frozen).refs["branches"]
    assert read_commits
    assert all(len(sha) == 40 for sha in read_commits.values())

    read_all([to_read(joan)], reader(datetime(2030, 7, 8, tzinfo=UTC)))
    path = reading_path(to_read(joan))
    by_the_batch = github.files()[path]
    github.commit_by_hand(
        "workspace-data", path, encode(replace(decode(by_the_batch), refs={}))
    )
    reader(datetime(2030, 7, 9, tzinfo=UTC)).refresh(to_read(joan))

    history = github.history(path)
    assert len(history) == 4
    assert by_the_batch != frozen
    assert history[-1] != frozen
    assert store_on(github).frozen_reading(written.readings[0]) == frozen


def test_a_dry_run_writes_nothing_and_says_what_it_would_write(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, ADA, AFTER_THE_READING_DAY)
    write(tmp_path, ADA.github_login, record(ADA))
    write(tmp_path, GRACE.github_login, {"standing": "proposed", "competencies": []})

    report = post(tmp_path, records_on(github), ROSTER, None)

    assert report.done == {
        ADA.github_login: "would write a record, proposed, C1 Basic, C2 Basic, C3 Basic"
    }
    assert report.failed[GRACE.github_login] == (
        "not a record: Competency C1, C2, C3 missing"
    )
    assert github.write_requests == 0


def test_the_command_takes_a_folder_of_records(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "records"
    write(folder, ADA.github_login, record(ADA))
    write(folder, GRACE.github_login, "{}")
    settings = Settings(
        _env_file=None,
        course_folder=str(TWO_GROUP_FIXTURE.folder),
        roster_file=str(TWO_GROUP_FIXTURE.roster_file),
    )

    code = main(["records", str(folder), "--dry-run"], settings)

    printed = capsys.readouterr().out.splitlines()
    assert code == 1
    assert printed[:2] == [
        "1 done, 1 failed",
        f"  {ADA.github_login}: would write a record, proposed, "
        "C1 Basic, C2 Basic, C3 Basic",
    ]
    assert printed[2].startswith(f"  {GRACE.github_login}: FAILED, not a record")


def test_the_commands_dry_run_names_a_repository_left_unread(
    tmp_path: Path, github: FakeGitHub, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "records"
    write(folder, ADA.github_login, record(ADA))
    settings = Settings(
        _env_file=None,
        course_folder=str(TWO_GROUP_FIXTURE.folder),
        roster_file=str(TWO_GROUP_FIXTURE.roster_file),
        repository=github.repository,
    )
    connections = Connections(
        store=lambda: store_on(github), data=lambda: data_on(github)
    )

    code = main(["records", str(folder), "--dry-run"], settings, connections)

    assert code == 0
    assert "ada-willow has no stored reading of ada-willow/lendly" in (
        capsys.readouterr().out
    )
    assert github.write_requests == 0


def test_first_records_keep_under_githubs_limits_with_their_frozen_readings(
    tmp_path: Path,
) -> None:
    github, clock = FakeGitHub(), FakeClock()
    github.commit_by_hand("workspace-data", "roster.csv", b"github_login\n")
    writes: list[float] = []

    def counted(request: httpx.Request) -> httpx.Response:
        if request.method != "GET":
            writes.append(clock())
        return github.handle(request)

    http = httpx.Client(
        base_url="https://api.github.com", transport=httpx.MockTransport(counted)
    )
    store = GitHubStore(http, github.repository, github.store_app_slug)
    many = [
        Student(5000 + n, f"student-{n}", f"Student {n}", "Willow", Repository("x/y"))
        for n in range(150)
    ]
    for student in many:
        store_reading(github, student, AFTER_THE_READING_DAY)
        write(tmp_path, student.github_login, record(student))

    report = post(
        tmp_path,
        records_on(github, many),
        many,
        store,
        pace=Pace(clock=clock, sleep=clock.sleep),
    )

    assert len(report.done) == 150
    assert len(writes) == 450
    assert max(sum(1 for t in writes if s <= t < s + 60) for s in writes) <= 60
    assert max(sum(1 for t in writes if s <= t < s + 3600) for s in writes) <= 400
