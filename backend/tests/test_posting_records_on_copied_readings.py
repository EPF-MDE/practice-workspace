from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from conftest import store_on
from fake_github import FakeGitHub
from test_posting_records import (
    ADA,
    AFTER_THE_READING_DAY,
    BEFORE_THE_READING_DAY,
    GRACE,
    ROSTER,
    latest,
    record,
    records_on,
    store_reading,
    write,
)

from app.posting import post
from app.roster import Student
from app.store import CopiedReadingPayload, DeclarationPayload

VIDEOS = "https://drive.example.org/folders/abc"
ADAS_REPOSITORY = "https://github.com/Ada-Willow/lendly/tree/main"


@pytest.fixture
def github() -> FakeGitHub:
    found = FakeGitHub()
    found.commit_by_hand("workspace-data", "roster.csv", b"github_login\n")
    return found


def copy_of(
    github: FakeGitHub,
    student: Student,
    link: str = VIDEOS,
    copied_at: datetime = AFTER_THE_READING_DAY,
) -> str:
    reading = CopiedReadingPayload.model_validate(
        {
            "link": link,
            "copied_at": copied_at,
            "competencies": ["C1"],
            "files": [{"path": "talk.mp4", "sha256": "a1" * 32}],
            "facts": [],
        }
    )
    return store_on(github).send_copied_reading(student, reading).path


def posted(
    tmp_path: Path, github: FakeGitHub, student: Student, content: Any
) -> str | None:
    folder = tmp_path / "records"
    write(folder, student.github_login, content)
    report = post(
        folder,
        records_on(github),
        ROSTER,
        store_on(github),
        only=[student.github_login],
    )
    return report.failed.get(student.github_login)


def test_a_record_rests_on_the_copied_reading_its_file_names(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, ADA, AFTER_THE_READING_DAY)
    path = copy_of(github, ADA)

    refused = posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [path]})

    assert refused is None
    written = latest(store_on(github), ADA)
    assert written is not None
    assert written.copied_readings == [path]
    assert [r.repository for r in written.readings] == [ADA.evidence_project]


def test_a_copied_reading_that_does_not_exist_is_refused_by_name(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, ADA, AFTER_THE_READING_DAY)
    path = copy_of(github, ADA).replace("-0001.json", "-0002.json")

    refused = posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [path]})

    assert refused == f"{path}: no such copied reading"
    assert latest(store_on(github), ADA) is None


def test_a_copied_reading_of_another_student_is_refused_by_name(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, ADA, AFTER_THE_READING_DAY)
    path = copy_of(github, GRACE)

    refused = posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [path]})

    assert refused == f"{path} is a copied reading of grace-cedar, not of ada-willow"
    assert latest(store_on(github), ADA) is None


def test_a_copied_reading_made_before_the_reading_day_is_refused_by_name(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, ADA, AFTER_THE_READING_DAY)
    path = copy_of(github, ADA, copied_at=BEFORE_THE_READING_DAY)

    refused = posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [path]})

    assert refused == (
        f"{path} was copied on 2030-07-01T09:00:00+00:00, before the Reading Day"
    )
    assert latest(store_on(github), ADA) is None


def test_a_student_whose_repository_was_never_read_rests_on_a_copied_reading_of_it(
    tmp_path: Path, github: FakeGitHub
) -> None:
    path = copy_of(github, ADA, ADAS_REPOSITORY)

    refused = posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [path]})

    assert refused is None
    written = latest(store_on(github), ADA)
    assert written is not None
    assert (written.readings, written.copied_readings) == ([], [path])


def declares_another_link(github: FakeGitHub, student: Student) -> None:
    declaration = {"url": VIDEOS, "what_to_read": "The talk", "host": "other"}
    store_on(github).send_declaration(
        student,
        None,
        DeclarationPayload.model_validate(
            declaration | {"repository_path": None, "access_when_declared": "other"}
        ),
    )


def test_a_student_who_declared_no_repository_rests_on_copied_readings_alone(
    tmp_path: Path, github: FakeGitHub
) -> None:
    declares_another_link(github, ADA)
    path = copy_of(github, ADA)

    refused = posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [path]})

    assert refused is None
    written = latest(store_on(github), ADA)
    assert written is not None
    assert (written.readings, written.copied_readings) == ([], [path])


def test_a_repository_read_before_the_reading_day_only_is_covered_by_its_copied_reading(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, ADA, BEFORE_THE_READING_DAY)
    path = copy_of(github, ADA, ADAS_REPOSITORY)

    refused = posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [path]})

    assert refused is None
    written = latest(store_on(github), ADA)
    assert written is not None
    assert (written.readings, written.copied_readings) == ([], [path])


NEVER_READ = "ada-willow has no stored reading of ada-willow/lendly"
READ_TOO_EARLY = (
    "ada-willow's reading of ada-willow/lendly was last checked on "
    "2030-07-01T09:00:00+00:00, before the Reading Day"
)


@pytest.mark.parametrize("dry_run", [False, True])
@pytest.mark.parametrize(
    ("read_at", "unread"),
    [(None, NEVER_READ), (BEFORE_THE_READING_DAY, READ_TOO_EARLY)],
)
def test_a_record_on_a_copied_reading_of_another_link_names_the_repository_left_unread(
    tmp_path: Path,
    github: FakeGitHub,
    read_at: datetime | None,
    unread: str,
    dry_run: bool,
) -> None:
    if read_at:
        store_reading(github, ADA, read_at)
    content = record(ADA) | {"copied_readings": [copy_of(github, ADA)]}
    write(tmp_path, ADA.github_login, content)

    store = None if dry_run else store_on(github)
    report = post(tmp_path, records_on(github), ROSTER, store)

    assert report.failed == {}
    written = "would write a record" if dry_run else "record version 1 written"
    assert report.done == {
        ADA.github_login: f"{written}, proposed, C1 Basic, C2 Basic, C3 Basic; "
        f"left unread: {unread}"
    }


def test_a_later_record_names_a_copied_reading_and_keeps_the_frozen_ones(
    tmp_path: Path, github: FakeGitHub
) -> None:
    frozen = store_reading(github, ADA, AFTER_THE_READING_DAY)
    posted(tmp_path, github, ADA, record(ADA))
    first = latest(store_on(github), ADA)
    store_reading(github, ADA, datetime(2030, 7, 9, tzinfo=UTC))
    path = copy_of(github, ADA)

    refused = posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [path]})

    assert refused is None
    separate = store_on(github)
    later = latest(separate, ADA)
    assert first is not None
    assert later is not None
    assert later.copied_readings == [path]
    assert later.readings == first.readings
    assert separate.frozen_reading(later.readings[0]) == frozen


def test_only_a_record_that_names_the_new_copy_rests_on_it(
    tmp_path: Path, github: FakeGitHub
) -> None:
    old = copy_of(github, ADA, ADAS_REPOSITORY)
    posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [old]})
    new = copy_of(github, ADA, ADAS_REPOSITORY, datetime(2030, 7, 6, 9, tzinfo=UTC))

    proposed = latest(store_on(github), ADA)
    posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [new]})

    again = latest(store_on(github), ADA)
    assert proposed is not None
    assert again is not None
    assert proposed.copied_readings == [old]
    assert again.copied_readings == [new]


def test_a_validation_that_names_no_copied_reading_keeps_the_proposals(
    tmp_path: Path, github: FakeGitHub
) -> None:
    path = copy_of(github, ADA, ADAS_REPOSITORY)
    posted(tmp_path, github, ADA, record(ADA) | {"copied_readings": [path]})
    store_reading(github, ADA, AFTER_THE_READING_DAY)

    refused = posted(tmp_path, github, ADA, record(ADA, "validated", "Solid"))

    assert refused is None
    validated = latest(store_on(github), ADA)
    assert validated is not None
    assert validated.standing == "validated"
    assert (validated.readings, validated.copied_readings) == ([], [path])


NOTHING_TO_READ = {"standing": "proposed", "nothing_to_read": True}


def test_a_student_who_gave_nothing_to_read_has_a_record_that_says_so(
    tmp_path: Path, github: FakeGitHub
) -> None:
    assert posted(tmp_path, github, ADA, NOTHING_TO_READ) is None
    validated = NOTHING_TO_READ | {"standing": "validated"}

    assert posted(tmp_path, github, ADA, validated) is None

    written = latest(store_on(github), ADA)
    assert written is not None
    assert (written.standing, written.nothing_to_read) == ("validated", True)


def test_nothing_to_read_is_refused_for_a_student_with_a_stored_reading(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, ADA, BEFORE_THE_READING_DAY)

    refused = posted(tmp_path, github, ADA, NOTHING_TO_READ)

    assert refused == (
        "ada-willow has something to read: a stored reading of ada-willow/lendly"
    )
    assert latest(store_on(github), ADA) is None


def test_nothing_to_read_is_refused_for_a_student_with_a_copied_reading(
    tmp_path: Path, github: FakeGitHub
) -> None:
    path = copy_of(github, ADA)

    refused = posted(tmp_path, github, ADA, NOTHING_TO_READ)

    assert refused == f"ada-willow has something to read: {path}"
    assert latest(store_on(github), ADA) is None


def test_nothing_to_read_is_refused_once_a_record_rests_on_frozen_readings(
    tmp_path: Path, github: FakeGitHub
) -> None:
    store_reading(github, ADA, AFTER_THE_READING_DAY)
    posted(tmp_path, github, ADA, record(ADA))
    declares_another_link(github, ADA)

    refused = posted(tmp_path, github, ADA, NOTHING_TO_READ)

    assert refused == "ada-willow has something to read: what their record rests on"


def test_once_access_is_restored_a_record_with_levels_freezes_the_reading(
    tmp_path: Path, github: FakeGitHub
) -> None:
    posted(tmp_path, github, ADA, NOTHING_TO_READ)
    stored = store_reading(github, ADA, AFTER_THE_READING_DAY)

    assert posted(tmp_path, github, ADA, record(ADA)) is None

    separate = store_on(github)
    written = latest(separate, ADA)
    assert written is not None
    assert not written.nothing_to_read
    assert separate.frozen_reading(written.readings[0]) == stored


def test_a_dry_run_says_that_there_is_nothing_to_read(
    tmp_path: Path, github: FakeGitHub
) -> None:
    write(tmp_path, ADA.github_login, NOTHING_TO_READ)

    report = post(tmp_path, records_on(github), ROSTER, None)

    assert report.done == {
        ADA.github_login: "would write a record, proposed, nothing to read"
    }
