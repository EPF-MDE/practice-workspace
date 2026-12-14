from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fake_github import FakeGitHub

from app.content import NamedReading, ReadingName
from app.course import CourseBranches, PointsToRead
from app.evidence_reading import EvidenceRecord, StoredRecords
from app.repository_reading import (
    CompetencyReading,
    DirectoryReadings,
    Fact,
    GitHubWorkspaceData,
    PointId,
    ReadingStore,
    RepositoryReader,
    RepositoryReading,
    StudentToRead,
    WorkspaceDataReadings,
)
from app.repository_reading.recorded import RecordedGitHub, load_recording
from app.repository_reading.storage import decode, encode
from app.roster import Repository
from app.store import ReadingToFreeze

from .conftest import ADA_OF_WILLOW, LENDLY, evidence_record, github_store

AT = datetime(2030, 7, 5, 8, 0, tzinfo=UTC)
RECORDINGS = Path(__file__).parent.parent / "repository_reading" / "fixtures"
PATH = "repository-readings/ada-willow/ada-willow/lendly.json"
OTHER_POINTS: PointsToRead = {
    "C1": {"C1.k": NamedReading(ReadingName.MERGE_RULE)},
    "C2": {
        "C2.m": NamedReading(ReadingName.JOB_PRESENT, {"job": "lint"}),
        "C2.n": NamedReading(ReadingName.DECLARED_LINK),
    },
}
ADA = StudentToRead("ada-willow", "Willow", LENDLY, points=OTHER_POINTS)


def _on_a_data_branch(github: FakeGitHub, tmp_path: Path) -> ReadingStore:
    return WorkspaceDataReadings(
        GitHubWorkspaceData(github.repository, lambda: "t", github.client())
    )


def _in_a_folder(github: FakeGitHub, tmp_path: Path) -> ReadingStore:
    return DirectoryReadings(tmp_path)


Readings = Callable[[], ReadingStore]


@pytest.fixture(params=[_on_a_data_branch, _in_a_folder], ids=["data", "folder"])
def readings(
    request: pytest.FixtureRequest, github: FakeGitHub, tmp_path: Path
) -> Readings:
    made: Callable[[FakeGitHub, Path], ReadingStore] = request.param
    github.commit_by_hand("workspace-data", "roster.csv", b"")
    return lambda: made(github, tmp_path)


def reading_of_the_other_points() -> RepositoryReading:
    return RepositoryReading(
        ADA,
        "main",
        AT,
        AT,
        branches_read=2,
        pull_requests_read=1,
        empty=False,
        competencies={
            "C1": CompetencyReading(
                "C1",
                [Fact(PointId("C1.k"), "The ruleset on `main` requires `test`.")],
                [],
                [],
            ),
            "C2": CompetencyReading("C2", [], [PointId("C2.m")], [PointId("C2.n")]),
        },
        changed_files=[Fact(None, "`work` changes 1 file.", detail={"files": []})],
        made_for=OTHER_POINTS,
    )


STORED_BY_A_CLOSED_LIST_OF_POINTS: dict[str, Any] = {
    "branches_read": 1,
    "pull_requests_read": 0,
    "default_branch": "main",
    "empty": False,
    "facts_computed_at": "2030-07-05T08:00:00+00:00",
    "last_checked_at": "2030-07-05T08:00:00+00:00",
    "student": {
        "login": "ada-willow",
        "project": "Willow",
        "evidence_project": "Ada-Willow/Lendly",
    },
    "competencies": {
        "C1": {
            "competency": "C1",
            "facts": [
                {
                    "point": "C1",
                    "text": "`work` changes 1 file.",
                    "credited_to": "student",
                    "link": None,
                    "detail": {"files": [{"path": "a.py"}]},
                }
            ],
            "nothing_found": [],
            "not_visible": [],
        },
        "C2": {
            "competency": "C2",
            "facts": [
                {
                    "point": "C2.a",
                    "text": "A job runs.",
                    "credited_to": "student",
                    "link": None,
                    "detail": {},
                }
            ],
            "nothing_found": ["C2.b"],
            "not_visible": ["C2.f"],
        },
    },
}


def written(data: dict[str, Any]) -> bytes:
    return json.dumps(data, indent=1).encode()


def test_a_reading_of_points_with_other_ids_reads_back_as_written(
    readings: Readings,
) -> None:
    readings().save(reading_of_the_other_points())

    assert readings().load(ADA) == reading_of_the_other_points()


def test_a_reading_is_written_with_its_version_and_the_readings_it_was_made_for(
    tmp_path: Path,
) -> None:
    DirectoryReadings(tmp_path).save(reading_of_the_other_points())

    stored = json.loads((tmp_path / PATH).read_bytes())

    assert stored["point_ids"] == 3
    assert stored["made_for"] == {
        "C1": {"C1.k": {"reading": "merge-rule", "parameters": {}}},
        "C2": {
            "C2.m": {"reading": "job-present", "parameters": {"job": "lint"}},
            "C2.n": {"reading": "declared-link", "parameters": {}},
        },
    }
    assert [f["point"] for f in stored["changed_files"]] == [None]
    assert [f["point"] for f in stored["competencies"]["C1"]["facts"]] == ["C1.k"]
    assert stored["competencies"]["C2"]["nothing_found"] == ["C2.m"]
    assert stored["competencies"]["C2"]["not_visible"] == ["C2.n"]


@pytest.mark.parametrize(
    ("version", "fact_on", "nothing_on"),
    [(2, "C2.a", "C2.b"), (1, "C2.b", "C2.a")],
    ids=["closed list", "before the C2 swap"],
)
def test_a_reading_of_an_earlier_version_reads_as_it_always_did(
    tmp_path: Path, version: int, fact_on: str, nothing_on: str
) -> None:
    stored = STORED_BY_A_CLOSED_LIST_OF_POINTS | (
        {"point_ids": version} if version > 1 else {}
    )
    (tmp_path / PATH).parent.mkdir(parents=True)
    (tmp_path / PATH).write_bytes(written(stored))

    found = DirectoryReadings(tmp_path).load(ADA)

    assert found is not None
    assert [(f.point, f.text) for f in found["C2"].facts] == [(fact_on, "A job runs.")]
    assert found["C2"].nothing_found == [nothing_on]
    assert found["C2"].not_visible == ["C2.f"]
    assert found["C1"].facts == []
    assert found["C1"].nothing_found == []
    assert [(f.point, f.text) for f in found.changed_files] == [
        (None, "`work` changes 1 file.")
    ]
    assert found.made_for is None
    assert not found.made_for_the_points_of(replace(ADA, points={}))
    assert (tmp_path / PATH).read_bytes() == written(stored)


def test_a_reading_of_an_earlier_version_is_never_rewritten_on_the_data_branch(
    github: FakeGitHub,
) -> None:
    stored = written(STORED_BY_A_CLOSED_LIST_OF_POINTS | {"point_ids": 2})
    github.commit_by_hand("workspace-data", PATH, stored)
    data = GitHubWorkspaceData(github.repository, lambda: "t", github.client())

    assert WorkspaceDataReadings(data).load(ADA) is not None

    assert github.history(PATH) == [stored]


def _record_resting_on(github: FakeGitHub, frozen: bytes) -> EvidenceRecord:
    store = github_store(github)
    store.send_evidence_record(
        ADA_OF_WILLOW, evidence_record(), [ReadingToFreeze(LENDLY, frozen)]
    )
    found = StoredRecords(github_store(github), lambda: [ADA_OF_WILLOW]).record(
        ADA_OF_WILLOW.github_login
    )
    assert isinstance(found, EvidenceRecord)
    return found


def _frozen_of(version: int) -> bytes:
    stored = json.loads(json.dumps(STORED_BY_A_CLOSED_LIST_OF_POINTS))
    stored["competencies"]["C1"]["facts"][0]["point"] = "C1.a"
    stored["competencies"]["C1"]["not_visible"] = ["C1.b"]
    stored["point_ids"] = version
    if version == 3:
        stored["changed_files"] = []
        stored["made_for"] = {}
    return written(stored)


@pytest.mark.parametrize("version", [2, 3])
def test_a_record_reads_the_facts_of_a_frozen_reading_of_either_version(
    github: FakeGitHub, version: int
) -> None:
    frozen = _frozen_of(version)

    record = _record_resting_on(github, frozen).competency("C1")

    assert [f.text for f in record.point("C1.a").facts] == ["`work` changes 1 file."]
    assert record.point("C1.b").not_seen is not None
    (path,) = [
        p for p in github.files("workspace-data") if p.startswith("frozen-readings/")
    ]
    assert github.history(path) == [frozen]


def test_a_live_reading_of_an_earlier_version_is_read_again(
    github: FakeGitHub,
) -> None:
    dorothy = StudentToRead(
        "dorothy-cedar",
        "Cedar",
        Repository("dorothy-cedar/skywatch"),
        Repository("example-course/skywatch"),
        CourseBranches("course-2026", ("course-2026",)),
        points={},
    )
    earlier = STORED_BY_A_CLOSED_LIST_OF_POINTS | {
        "point_ids": 2,
        "student": {
            "login": "dorothy-cedar",
            "project": "Cedar",
            "evidence_project": "dorothy-cedar/skywatch",
        },
    }
    path = "repository-readings/dorothy-cedar/dorothy-cedar/skywatch.json"
    github.commit_by_hand("workspace-data", path, written(earlier))
    data = GitHubWorkspaceData(github.repository, lambda: "t", github.client())
    recording = load_recording(RECORDINGS / "empty-repository.json.gz")
    reader = RepositoryReader(
        RecordedGitHub(recording), WorkspaceDataReadings(data), now=lambda: AT
    )

    assert reader.stored(dorothy) is None
    read_again = reader.read(dorothy)

    assert read_again.made_for == {}
    assert reader.stored(dorothy) == read_again
    assert json.loads(github.files("workspace-data")[path])["point_ids"] == 3


def test_a_record_reads_a_live_reading_of_an_earlier_version_once_frozen(
    github: FakeGitHub,
) -> None:
    frozen = encode(decode(_frozen_of(2)))

    record = _record_resting_on(github, frozen).competency("C1")

    assert json.loads(frozen)["made_for"] is None
    assert [f.text for f in record.point("C1.a").facts] == ["`work` changes 1 file."]
    assert record.point("C1.b").not_seen is not None
