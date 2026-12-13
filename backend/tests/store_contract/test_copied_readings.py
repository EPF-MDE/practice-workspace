from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from fake_github import FakeGitHub

from app.repository_reading import GitHubWorkspaceData, WorkspaceDataReadings
from app.repository_reading.reading import RepositoryReading, StudentToRead
from app.store import CopiedReadingPayload, Store

from .conftest import (
    ADA_OF_WILLOW,
    GRACE_OF_CEDAR,
    LENDLY,
    TO_FREEZE,
    evidence_record,
    github_store,
)

VIDEOS = "https://drive.example.org/folders/abc"
STORED = f"""{{
 "github_id": 1001,
 "login": "ada-willow",
 "link": "https://drive.example.org/folders/abc",
 "copied_at": "2030-01-15T09:30:00Z",
 "competencies": [
  "C1"
 ],
 "files": [
  {{
   "path": "demo/talk.mp4",
   "sha256": "{"a1" * 32}"
  }}
 ],
 "facts": [
  {{
   "point": "C1.a",
   "file": "demo/talk.mp4",
   "minute": 12,
   "seen": "Redraws the queue, été",
   "credited_to": "student",
   "tied_by": [
    "voice"
   ]
  }}
 ]
}}
"""


def copied(link: str = VIDEOS, **changes: Any) -> CopiedReadingPayload:
    return CopiedReadingPayload.model_validate(
        {
            "link": link,
            "copied_at": "2030-01-15T09:30:00+00:00",
            "competencies": ["C1"],
            "files": [{"path": "demo/talk.mp4", "sha256": "a1" * 32}],
            "facts": [
                {
                    "point": "C1.a",
                    "file": "demo/talk.mp4",
                    "minute": 12,
                    "seen": "Redraws the queue, été",
                    "credited_to": "student",
                    "tied_by": ["voice"],
                }
            ],
        }
        | changes
    )


def test_a_copied_reading_reads_the_same_by_its_path_after_a_later_one(
    store: Store,
) -> None:
    first = store.send_copied_reading(ADA_OF_WILLOW, copied())
    later = store.send_copied_reading(ADA_OF_WILLOW, copied(facts=[]))

    assert later.path != first.path
    assert (first.github_id, first.login) == (1001, "ada-willow")
    assert first.reading == copied()
    assert store.copied_reading(first.path) == first
    assert store.copied_reading(later.path) == later


def test_the_current_copied_readings_are_the_latest_copy_of_each_link(
    store: Store,
) -> None:
    site = "https://ada.example.org"
    store.send_copied_reading(ADA_OF_WILLOW, copied())
    latest = store.send_copied_reading(
        ADA_OF_WILLOW, copied(copied_at="2030-01-16T01:00:00+02:00")
    )
    store.send_copied_reading(ADA_OF_WILLOW, copied())
    store.send_copied_reading(ADA_OF_WILLOW, copied(site))
    posted_last = store.send_copied_reading(ADA_OF_WILLOW, copied(site, facts=[]))
    store.send_copied_reading(GRACE_OF_CEDAR, copied())

    current = store.copied_readings(ADA_OF_WILLOW)

    assert {c.reading.link: c for c in current} == {VIDEOS: latest, site: posted_last}
    assert len(current) == 2


def test_a_student_with_no_copied_reading_has_none_current(store: Store) -> None:
    assert store.copied_readings(ADA_OF_WILLOW) == []


@pytest.mark.parametrize(
    "path",
    [
        "copied-readings/ada-willow/0123456789abcdef-20300115T093000Z-0001.json",
        "copied-readings/../repository-readings/ada-willow.json",
        "frozen-readings/ada-willow/ada-willow/lendly.json",
    ],
    ids=["never-posted", "climbs-out", "another-folder"],
)
def test_a_path_that_holds_no_copied_reading_reads_as_none(
    store: Store, path: str
) -> None:
    store.send_copied_reading(ADA_OF_WILLOW, copied())
    store.send_evidence_record(ADA_OF_WILLOW, evidence_record(), TO_FREEZE)

    assert store.copied_reading(path) is None


@pytest.mark.parametrize(
    "change",
    [
        {"copied_at": None},
        {"copied_at": "2030-01-15T09:30:00"},
        {"link": " "},
        {"competencies": []},
        {"files": [{"path": "demo/talk.mp4"}]},
        {"files": [{"path": "demo/talk.mp4", "sha256": "a1"}]},
        {"files": [{"path": "demo/talk.mp4", "sha256": "a1" * 32}] * 2},
        {"files": [{"path": "other.mp4", "sha256": "a1" * 32}]},
        *(
            {"files": [{"path": path, "sha256": "a1" * 32}], "facts": []}
            for path in (
                "",
                "/Users/x/a.mp4",
                "../a.mp4",
                "a/../../b",
                "C:\\a",
                "..\\a",
            )
        ),
        *(
            {"facts": [copied().facts[0].model_dump() | fact]}
            for fact in ({"minute": -1}, {"seen": " "}, {"tied_by": ["rumour"]})
        ),
    ],
)
def test_a_copied_reading_that_does_not_hold_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        copied(**change)


def test_no_later_write_changes_a_copied_reading_on_the_data_branch(
    github: FakeGitHub,
) -> None:
    store = github_store(github)
    first = store.send_copied_reading(ADA_OF_WILLOW, copied())
    written = github.files("workspace-data")[first.path]
    assert written.decode() == STORED

    later = store.send_copied_reading(ADA_OF_WILLOW, copied(facts=[]))
    data = GitHubWorkspaceData(github.repository, lambda: "t", github.client())
    readings = WorkspaceDataReadings(data)
    read_at = datetime(2030, 1, 16, tzinfo=UTC)
    student = StudentToRead("ada-willow", "Willow", LENDLY)
    readings.save(RepositoryReading(student, "main", read_at, read_at, 1, 0, False, {}))

    assert github.history(first.path) == [written]
    assert "repository-readings/ada-willow/ada-willow/lendly.json" in github.files(
        "workspace-data"
    )
    restarted = github_store(github)
    assert restarted.copied_reading(first.path) == first
    assert restarted.copied_readings(ADA_OF_WILLOW) == [later]


def test_a_copied_reading_is_posted_though_the_data_branch_moved_meanwhile(
    github: FakeGitHub,
) -> None:
    github.refuse_next_file_writes = 2

    sent = github_store(github).send_copied_reading(ADA_OF_WILLOW, copied())

    assert github_store(github).copied_reading(sent.path) == sent
