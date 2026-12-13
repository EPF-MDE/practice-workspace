import json
from pathlib import Path
from typing import Any

import pytest
from conftest import store_on
from courses_under_test import TWO_GROUP_FIXTURE
from fake_github import FakeGitHub

from app.course import load_course
from app.posting import Pace, copied_readings, main, post
from app.settings import Settings

ROSTER = list(TWO_GROUP_FIXTURE.roster(TWO_GROUP_FIXTURE.roster_csv))
ADA, GRACE = ROSTER[0], ROSTER[1]
COURSE = load_course(str(TWO_GROUP_FIXTURE.folder)).course
assert COURSE is not None
COPIED_READINGS = copied_readings(COURSE)
VIDEOS, SITE = "https://drive.example.org/folders/abc", "https://ada.example.org"
FACT = {
    "point": "C1.a",
    "file": "demo/talk.mp4",
    "minute": 12,
    "seen": "Redraws the queue",
    "credited_to": "student",
    "tied_by": ["voice", "account"],
}


def reading(link: str = VIDEOS, **changes: Any) -> dict[str, Any]:
    return {
        "link": link,
        "copied_at": "2030-01-15T09:30:00+00:00",
        "competencies": ["C1"],
        "files": [{"path": "demo/talk.mp4", "sha256": "a1" * 32}],
        "left_out": ["demo-2.mp4: added 2 days after the Reading Day"],
        "facts": [FACT],
    } | changes


def write(folder: Path, login: str, *readings: dict[str, Any]) -> None:
    folder.mkdir(exist_ok=True)
    (folder / f"{login}.json").write_text(json.dumps({"readings": readings}))


@pytest.fixture
def github() -> FakeGitHub:
    return FakeGitHub()


def test_each_students_copied_readings_are_posted_and_a_separate_store_reads_them(
    tmp_path: Path, github: FakeGitHub
) -> None:
    write(tmp_path, ADA.github_login, reading(), reading(SITE, facts=[]))
    write(tmp_path, GRACE.github_login, reading())

    report = post(tmp_path, COPIED_READINGS, ROSTER, store_on(github))

    assert report.failed == {}
    assert report.done == {
        ADA.github_login: f"2 copied readings written, {VIDEOS} 1 facts, "
        f"{SITE} 0 facts",
        GRACE.github_login: f"1 copied readings written, {VIDEOS} 1 facts",
    }
    separate = store_on(github)
    ada = {c.reading.link: c.reading for c in separate.copied_readings(ADA)}
    assert set(ada) == {VIDEOS, SITE}
    assert ada[VIDEOS].facts[0].minute == 12
    assert len(separate.copied_readings(GRACE)) == 1


@pytest.mark.parametrize(
    "readings",
    [
        [],
        [reading(), reading()],
        [reading(competencies=["C9"])],
        [reading(facts=[FACT | {"point": "C1.zz"}])],
        [reading(facts=[FACT | {"point": "C2.a"}])],
        [reading(copied_at=None)],
        [reading(files=[{"path": "demo/talk.mp4"}])],
        [reading(facts=[FACT | {"file": "demo/other.mp4"}])],
        [reading(files=[{"path": "/Users/x/a.mp4", "sha256": "a1" * 32}], facts=[])],
        [reading(files=[{"path": "../a.mp4", "sha256": "a1" * 32}], facts=[])],
    ],
    ids=[
        "no-reading",
        "a-link-twice",
        "no-such-competency",
        "no-such-point",
        "a-point-of-a-competency-it-is-not-read-for",
        "no-date",
        "no-hash",
        "a-file-not-on-the-list",
        "an-absolute-path",
        "a-path-that-climbs-out",
    ],
)
def test_a_refused_file_writes_nothing_for_its_student_and_stops_no_other(
    tmp_path: Path, github: FakeGitHub, readings: list[dict[str, Any]]
) -> None:
    good_then_bad = [reading(SITE), *readings] if readings else []
    write(tmp_path, ADA.github_login, *good_then_bad)
    write(tmp_path, GRACE.github_login, reading())
    write(tmp_path, "nobody-here", reading())

    report = post(tmp_path, COPIED_READINGS, ROSTER, store_on(github))

    assert report.exit_code == 1
    assert list(report.done) == [GRACE.github_login]
    assert report.failed[ADA.github_login].startswith("not copied readings")
    assert report.failed["nobody-here"] == "nobody-here.json names nobody on the Roster"
    assert store_on(github).copied_readings(ADA) == []


def test_each_copied_reading_is_paced_as_a_write(
    tmp_path: Path, github: FakeGitHub
) -> None:
    now = [0.0]

    def sleep(seconds: float) -> None:
        now[0] += seconds

    links = [f"{SITE}/{n}" for n in range(7)]
    write(tmp_path, ADA.github_login, *(reading(link) for link in links))
    write(tmp_path, GRACE.github_login, reading())

    pace = Pace(per_minute=7, clock=lambda: now[0], sleep=sleep)
    report = post(tmp_path, COPIED_READINGS, ROSTER, store_on(github), pace=pace)

    assert report.failed == {}
    assert now[0] == 60.0


def test_the_command_says_in_a_dry_run_what_it_would_write(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, ADA.github_login, reading())
    write(tmp_path, GRACE.github_login, reading(competencies=["C9"]))
    settings = Settings(
        _env_file=None,
        course_folder=str(TWO_GROUP_FIXTURE.folder),
        roster_file=str(TWO_GROUP_FIXTURE.roster_file),
    )

    code = main(["copied-readings", str(tmp_path), "--dry-run"], settings)

    printed = capsys.readouterr().out.splitlines()
    assert code == 1
    assert printed[:2] == [
        "1 done, 1 failed",
        f"  {ADA.github_login}: would write 1 copied readings, {VIDEOS} 1 facts",
    ]
    assert printed[2].startswith(f"  {GRACE.github_login}: FAILED, not copied readings")
