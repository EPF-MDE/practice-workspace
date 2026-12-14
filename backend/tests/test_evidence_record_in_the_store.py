from pathlib import Path

import pytest
from conftest import MakeClient, sign_in, store_on
from courses_under_test import DEMO_COURSE, CourseFolder
from fake_github import FakeGitHub
from fake_records_in_the_store import (
    DEMO_ROSTER,
    FAKE_RECORDS,
    demo_student,
    post_the_fake_record,
    post_the_fake_records,
)
from fastapi.testclient import TestClient

from app.__main__ import main
from app.evidence_reading import (
    EvidenceReading,
    EvidenceRecord,
    Fact,
    FactsMissing,
    NoRecord,
    RecordFiles,
    StoredRecords,
)
from app.settings import Settings
from app.store import Store

INSTRUCTOR = 9001
CEDAR = [s for s in DEMO_ROSTER if s.group == "Cedar"]


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def github() -> FakeGitHub:
    return FakeGitHub()


def instance(
    make_client: MakeClient, test_settings: Settings, store: Store, kind: str
) -> TestClient:
    client = make_client(
        settings=test_settings.model_copy(
            update={"store": kind, "instructor_github_id": INSTRUCTOR}
        ),
        store=store,
    )
    sign_in(client, INSTRUCTOR)
    return client


def evidence_reading_of(client: TestClient) -> EvidenceReading:
    reading: EvidenceReading = client.app.state.evidence_reading  # type: ignore[attr-defined]
    return reading


def without_a_record_once_open(client: TestClient, group: str) -> list[str]:
    opened = client.post(f"/api/instructor/groups/{group}/open")
    assert opened.status_code == 200
    names: list[str] = opened.json()["without_evidence_record"]
    return names


def facts(record: EvidenceRecord) -> list[Fact]:
    return [f for c in record.competencies for p in c.points for f in p.facts]


def names(*logins: str) -> set[str]:
    return {demo_student(login).name for login in logins}


def test_an_instance_on_the_github_store_reads_the_record_and_one_in_memory_the_fake(
    make_client: MakeClient, test_settings: Settings, github: FakeGitHub
) -> None:
    post_the_fake_record(store_on(github), "grace-cedar")
    on_github = instance(make_client, test_settings, store_on(github), "github")
    in_memory = instance(make_client, test_settings, store_on(github), "memory")

    from_the_store = set(without_a_record_once_open(on_github, "Cedar"))
    from_the_fake = set(without_a_record_once_open(in_memory, "Cedar"))

    assert from_the_store == {s.name for s in CEDAR} - names("grace-cedar")
    assert from_the_fake == {s.name for s in CEDAR} - names(
        "grace-cedar", "katherine-cedar", "mary-cedar", "hedy-cedar"
    )


def test_no_student_is_named_before_their_group_opens(
    make_client: MakeClient, test_settings: Settings, github: FakeGitHub
) -> None:
    client = instance(make_client, test_settings, store_on(github), "github")

    groups = client.get("/api/instructor/groups").json()["groups"]

    assert [g["without_evidence_record"] for g in groups] == [[], []]


def test_a_record_written_after_the_instance_started_is_seen_once_the_group_opens(
    make_client: MakeClient, test_settings: Settings, github: FakeGitHub
) -> None:
    client = instance(make_client, test_settings, store_on(github), "github")
    reading = evidence_reading_of(client)
    assert reading.record("grace-cedar") == NoRecord(login="grace-cedar")

    post_the_fake_record(store_on(github), "grace-cedar")

    assert reading.record("grace-cedar") == NoRecord(login="grace-cedar")
    assert names("grace-cedar").isdisjoint(without_a_record_once_open(client, "Cedar"))
    assert isinstance(reading.record("grace-cedar"), EvidenceRecord)


def test_the_facts_are_those_frozen_never_a_later_reading(
    make_client: MakeClient, test_settings: Settings, github: FakeGitHub
) -> None:
    post_the_fake_record(store_on(github), "margaret-willow")
    before = evidence_reading_of(
        instance(make_client, test_settings, store_on(github), "github")
    ).record("margaret-willow")
    assert isinstance(before, EvidenceRecord)
    for path in list(github.files()):
        github.commit_by_hand("workspace-data", path, b'{"point_ids": 2}')

    after = evidence_reading_of(
        instance(make_client, test_settings, store_on(github), "github")
    ).record("margaret-willow")

    fake = RecordFiles(FAKE_RECORDS).record("margaret-willow")
    assert isinstance(fake, EvidenceRecord)
    assert after == before
    assert facts(after) == facts(fake)


def test_a_student_whose_frozen_facts_are_lost_is_named_and_stops_nobody_else(
    make_client: MakeClient, test_settings: Settings, github: FakeGitHub
) -> None:
    post_the_fake_record(store_on(github), "katherine-cedar")
    post_the_fake_record(store_on(github), "grace-cedar")
    github.keep_only_the_latest_commit()
    client = instance(make_client, test_settings, store_on(github), "github")

    named = without_a_record_once_open(client, "Cedar")
    reading = evidence_reading_of(client)

    assert names("katherine-cedar") <= set(named)
    assert names("grace-cedar").isdisjoint(named)
    assert isinstance(reading.record("katherine-cedar"), FactsMissing)
    assert isinstance(reading.record("grace-cedar"), EvidenceRecord)


def test_following_a_group_reads_no_lost_facts_again(
    make_client: MakeClient, test_settings: Settings, github: FakeGitHub
) -> None:
    post_the_fake_record(store_on(github), "katherine-cedar")
    post_the_fake_record(store_on(github), "grace-cedar")
    github.keep_only_the_latest_commit()
    client = instance(make_client, test_settings, store_on(github), "github")
    named = without_a_record_once_open(client, "Cedar")
    reads = github.reads

    polled = [client.get("/api/instructor/groups") for _ in range(3)]

    assert github.reads == reads
    assert all(answer.status_code == 200 for answer in polled)
    assert names("katherine-cedar") <= set(named)


def generate(test_settings: Settings, store: Store, folder: Path, *only: str) -> int:
    argv = ["evidence-records", str(folder)]
    if only:
        argv += ["--only", ",".join(only)]
    return main(argv, settings=test_settings, store=lambda: store)


def test_the_generator_reads_the_whole_rosters_records(
    test_settings: Settings,
    github: FakeGitHub,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store = store_on(github)
    post_the_fake_records(store)

    exit_code = generate(test_settings, store, tmp_path)

    written = sorted(file.stem for file in tmp_path.glob("*.json"))
    in_the_store = StoredRecords(store_on(github), lambda: DEMO_ROSTER)
    assert exit_code == 1
    assert written == sorted(file.stem for file in FAKE_RECORDS.glob("*.json"))
    for login in written:
        assert RecordFiles(tmp_path).record(login) == in_the_store.record(login)
    named = capsys.readouterr().err
    assert all(
        s.github_login in named for s in DEMO_ROSTER if s.github_login not in written
    )


def test_the_generator_reads_one_students_record(
    test_settings: Settings, github: FakeGitHub, tmp_path: Path
) -> None:
    store = store_on(github)
    post_the_fake_records(store)

    exit_code = generate(test_settings, store, tmp_path, "grace-cedar")

    assert exit_code == 0
    assert [file.stem for file in tmp_path.glob("*.json")] == ["grace-cedar"]
    assert isinstance(RecordFiles(tmp_path).record("grace-cedar"), EvidenceRecord)


def test_the_generator_names_a_student_whose_facts_are_lost_and_writes_the_others(
    test_settings: Settings,
    github: FakeGitHub,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    post_the_fake_record(store_on(github), "katherine-cedar")
    post_the_fake_record(store_on(github), "grace-cedar")
    github.keep_only_the_latest_commit()
    (tmp_path / "katherine-cedar.json").write_text("{}", encoding="utf-8")

    exit_code = generate(
        test_settings, store_on(github), tmp_path, "katherine-cedar", "grace-cedar"
    )

    assert exit_code == 1
    assert [file.stem for file in tmp_path.glob("*.json")] == ["grace-cedar"]
    assert "katherine-cedar" in capsys.readouterr().err


def test_the_generator_names_a_login_off_the_roster(
    test_settings: Settings,
    github: FakeGitHub,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = generate(test_settings, store_on(github), tmp_path, "nobody-here")

    assert exit_code == 1
    assert "nobody-here" in capsys.readouterr().err
