import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

import httpx
import pytest

from app.roster import Repository
from app.store import DeclarationPayload, Standing

from .roster_on_github import (
    ADA,
    AFTER,
    BEFORE,
    COURSE,
    GRACE,
    RosterOnGitHub,
    repository_of,
)


def test_a_server_error_is_tried_again_and_the_repository_is_stored() -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    roster.answers_first(ADA, httpx.Response(500))

    assert roster.read_repositories() == 0

    assert roster.clock.waits == [2]
    assert list(roster.stored_heads()) == [ADA.github_login]


def test_a_dropped_connection_is_tried_again_after_2_10_and_30_seconds() -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    dropped = httpx.ConnectError("dropped")
    roster.answers_first(ADA, dropped, httpx.Response(502), dropped)

    assert roster.read_repositories() == 0

    assert roster.clock.waits == [2, 10, 30]
    assert list(roster.stored_heads()) == [ADA.github_login]


def test_a_server_error_on_the_apps_installation_lookup_is_tried_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    roster.read_as_the_app(monkeypatch)
    roster.installs_the_app(ADA)
    roster.answers_first(ADA, httpx.Response(500), httpx.Response(503))

    assert roster.read_repositories() == 0

    assert roster.clock.waits == [2, 10]
    assert list(roster.stored_heads()) == [ADA.github_login]


def test_a_repository_that_still_fails_is_named_not_stored_and_the_others_go_on(
    capsys: pytest.CaptureFixture[str],
) -> None:
    roster = RosterOnGitHub(BEFORE, [ADA, GRACE])
    roster.answers_first(ADA, *[httpx.ReadTimeout("dropped")] * 4)

    assert roster.read_repositories() == 1

    assert roster.clock.waits == [2, 10, 30]
    assert list(roster.stored_heads()) == [GRACE.github_login]
    report = capsys.readouterr().out
    assert "1 repositories read" in report
    assert "1 failed" in report
    assert f"{ADA.github_login}, {repository_of(ADA)}: ReadTimeout" in report


LATER = "b" * 40
RATE_LIMITED = {"x-ratelimit-remaining": "0"}


def test_a_rate_limit_is_waited_out_to_its_reset_and_the_command_says_until_when(
    capsys: pytest.CaptureFixture[str],
) -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    until = BEFORE + timedelta(hours=1)
    reset = {**RATE_LIMITED, "x-ratelimit-reset": str(int(until.timestamp()))}
    roster.answers_first(ADA, httpx.Response(403, headers=reset))

    assert roster.read_repositories() == 0

    assert roster.clock.waits == [3600]
    assert list(roster.stored_heads()) == [ADA.github_login]
    assert COURSE.calendar.in_course_time(until) in capsys.readouterr().err


@pytest.mark.parametrize("status", [403, 429])
def test_a_rate_limit_on_the_apps_installation_lookup_is_waited_out(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    roster.read_as_the_app(monkeypatch)
    roster.installs_the_app(ADA)
    until = BEFORE + timedelta(hours=1)
    reset = {**RATE_LIMITED, "x-ratelimit-reset": str(int(until.timestamp()))}
    roster.answers_first(ADA, httpx.Response(status, headers=reset))

    assert roster.read_repositories() == 0

    assert roster.clock.waits == [3600]
    assert list(roster.stored_heads()) == [ADA.github_login]


def test_a_refused_installation_lookup_that_is_no_rate_limit_is_not_waited_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    roster.read_as_the_app(monkeypatch)
    roster.answers_first(ADA, httpx.Response(403))

    assert roster.read_repositories() == 0

    assert roster.clock.waits == []
    assert list(roster.stored_heads()) == [ADA.github_login]


def test_a_rate_limit_that_holds_past_its_reset_is_waited_out_a_minute_at_a_time() -> (
    None
):
    roster = RosterOnGitHub(BEFORE, [ADA])
    passed = {**RATE_LIMITED, "x-ratelimit-reset": str(int(BEFORE.timestamp()) - 5)}
    roster.answers_first(ADA, *[httpx.Response(429, headers=passed)] * 3)

    assert roster.read_repositories() == 0

    assert roster.clock.waits == [0, 60, 60]


def test_an_interrupted_run_keeps_what_it_read_and_the_next_one_resumes_there(
    capsys: pytest.CaptureFixture[str],
) -> None:
    roster = RosterOnGitHub(AFTER, [ADA, GRACE])
    commits_before = len(roster.course_repository.branches["workspace-data"])
    roster.answers_first(GRACE, KeyboardInterrupt())

    with pytest.raises(KeyboardInterrupt):
        roster.read_repositories()

    assert list(roster.stored_heads()) == [ADA.github_login]
    roster.requests.clear()
    capsys.readouterr()
    assert roster.read_repositories() == 0
    assert not roster.asked_for(ADA)
    assert set(roster.stored_heads()) == {ADA.github_login, GRACE.github_login}
    commits = len(roster.course_repository.branches["workspace-data"])
    assert commits - commits_before == 2
    report = capsys.readouterr().out
    assert "1 skipped" in report
    assert f"{ADA.github_login}, {repository_of(ADA)}: skipped" in report


def test_before_the_reading_day_a_run_reads_everything_again() -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    roster.read_repositories()
    roster.commits(ADA, LATER)

    assert roster.read_repositories() == 0

    assert roster.stored_heads() == {ADA.github_login: LATER}


def test_after_the_reading_day_a_reading_made_before_it_is_made_again() -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    roster.read_repositories()
    roster.commits(ADA, LATER)
    roster.clock.at = AFTER

    assert roster.read_repositories() == 0

    assert roster.stored_heads() == {ADA.github_login: LATER}


def test_a_reading_made_after_the_reading_day_is_kept_for_any_readings() -> None:
    roster = RosterOnGitHub(AFTER, [ADA])
    roster.read_repositories()
    path = f"repository-readings/{ADA.github_login}/{repository_of(ADA)}.json"
    stored = json.loads(roster.course_repository.files()[path])
    made_for_other_readings = json.dumps(stored | {"made_for": {}}).encode()
    roster.course_repository.commit_by_hand(
        "workspace-data", path, made_for_other_readings
    )
    first = roster.stored_heads()
    roster.commits(ADA, LATER)
    roster.requests.clear()

    assert roster.read_repositories() == 0

    assert not roster.asked_for(ADA)
    assert roster.stored_heads() == first


@pytest.mark.parametrize("at", [BEFORE, AFTER])
def test_a_named_student_is_read_again_on_either_side_of_the_reading_day(
    at: datetime,
) -> None:
    roster = RosterOnGitHub(at, [ADA, GRACE])
    roster.read_repositories()
    first = roster.stored_heads()
    roster.commits(ADA, LATER)
    roster.commits(GRACE, LATER)

    assert roster.read_repositories("--only", ADA.github_login) == 0

    assert roster.stored_heads() == {**first, ADA.github_login: LATER}


@pytest.mark.parametrize("at", [BEFORE, AFTER])
@pytest.mark.parametrize("standing", list(Standing))
def test_a_named_student_with_a_record_is_refused_and_the_others_are_read(
    at: datetime, standing: Standing, capsys: pytest.CaptureFixture[str]
) -> None:
    roster = RosterOnGitHub(at, [ADA, GRACE])
    roster.read_repositories()
    first = roster.stored_heads()
    roster.has_a_record(ADA, standing)
    roster.commits(ADA, LATER)
    roster.commits(GRACE, LATER)
    roster.requests.clear()
    capsys.readouterr()

    named = f"{ADA.github_login},{GRACE.github_login}"
    assert roster.read_repositories("--only", named) == 1

    assert not roster.asked_for(ADA)
    assert roster.stored_heads() == {**first, GRACE.github_login: LATER}
    report = capsys.readouterr().out
    assert "1 refused" in report
    assert f"{ADA.github_login}: refused" in report


def test_a_named_student_with_a_record_is_refused_on_the_rosters_projects_too() -> None:
    roster = RosterOnGitHub(AFTER, [ADA])
    roster.has_a_record(ADA, Standing.PROPOSED)

    assert roster.read_repositories("--roster-only", "--only", ADA.github_login) == 1

    assert not roster.asked_for(ADA)


def test_a_named_student_whose_record_says_nothing_to_read_is_read() -> None:
    roster = RosterOnGitHub(AFTER, [ADA])
    roster.has_nothing_to_read(ADA)

    assert roster.read_repositories("--only", ADA.github_login) == 0

    assert roster.asked_for(ADA)


def test_a_login_that_is_not_on_the_roster_is_refused_by_name_and_the_others_are_read(
    capsys: pytest.CaptureFixture[str],
) -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])

    assert roster.read_repositories("--only", f"nobody, {ADA.github_login}") == 1

    assert list(roster.stored_heads()) == [ADA.github_login]
    report = capsys.readouterr().out
    assert "1 refused" in report
    assert "nobody: refused" in report


def test_a_dry_run_writes_each_file_to_its_folder_as_soon_as_it_is_read(
    tmp_path: Path,
) -> None:
    roster = RosterOnGitHub(AFTER, [ADA, GRACE])
    roster.answers_first(GRACE, KeyboardInterrupt())

    with pytest.raises(KeyboardInterrupt):
        roster.read_repositories("--out", str(tmp_path))

    assert [p.parts[-3] for p in tmp_path.rglob("*.json")] == [ADA.github_login]
    assert roster.stored_heads() == {}


def declared(
    url: str, host: Literal["gitlab", "other"], repository: Repository | None = None
) -> DeclarationPayload:
    return DeclarationPayload(
        url=url,
        what_to_read="n",
        host=host,
        repository_path=repository,
        access_when_declared="not-checkable",
    )


def test_the_report_names_the_links_the_repository_reading_does_not_read(
    capsys: pytest.CaptureFixture[str],
) -> None:
    roster = RosterOnGitHub(AFTER, [ADA])
    on_gitlab = "https://gitlab.com/ada/api"
    folder = "https://drive.example/folder"
    roster.store.send_declaration(
        ADA,
        "C1",
        declared(on_gitlab, "gitlab", Repository("ada/api")),
    )
    roster.store.send_declaration(ADA, "C2", declared(folder, "other"))

    assert roster.read_repositories() == 0

    report = capsys.readouterr().out
    assert f"{ADA.github_login}, ada/api for C1" in report
    assert f"{ADA.github_login}, {folder} for C2" in report
    assert f"{ADA.github_login}, {repository_of(ADA)}: read for C3" in report
