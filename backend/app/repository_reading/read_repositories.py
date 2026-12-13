from __future__ import annotations

import argparse
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

from app.course import load_course
from app.github_app import API
from app.roster import Student, parse_roster
from app.settings import Settings
from app.store import GitHubStore, Store

from .batch import (
    NOT_ON_THE_ROSTER,
    REFUSED,
    evidence_projects,
    read_all,
    summary,
)
from .github import (
    HttpGitHub,
    Retries,
    TokenFor,
    installation_token,
    repository_tokens,
    static_token,
)
from .reader import RepositoryReader
from .storage import (
    DirectoryReadings,
    GitHubWorkspaceData,
    ReadingStore,
    WorkspaceDataReadings,
)

NAME = "read-repositories"
HELP = "read every Evidence Project of the Roster that is a GitHub repository"
USAGE = """Reads every Student's Evidence Projects, one file per Student and repository,
each read once for the Competencies that use it.

    cd backend
    # reads all repositories, each stored on workspace-data as soon as it is read
    uv run python -m app read-repositories
    # these Students only
    uv run python -m app read-repositories --only ada,grace
    # a dry run: the files go to DIR
    uv run python -m app read-repositories --out DIR
    # repositories read with `gh auth token`
    uv run python -m app read-repositories --gh-token ...
    # the roster's Evidence Projects only, not the Store's declarations
    uv run python -m app read-repositories --roster-only ...

Settings come from `app.settings` (this repository's `.env`, or the environment), and
each Group's Upstream repository from the Course folder they name.
Repositories are read with the Student Connector App's installation on each one, else
its installation `WORKSPACE_GITHUB_APP_INSTALLATION_ID` (`WORKSPACE_GITHUB_APP_*`), or
with `gh auth token` given `--gh-token`. The roster is read from, and the readings
written to, `workspace-data` with the Store App's token (`WORKSPACE_STORE_APP_*`),
unless `--roster` and `--out` are given. A Student's Evidence Project for a Competency
is the GitHub repository they declared for it, else the one they declared for every
Competency, read from the Store with the Store App's token, else the roster's when the
Course folder reads it (`read_when_none_declared = "roster"`); a GitLab project or
another link is named, not read, and a Competency with none is listed as not
declared for them.
About 3,700 requests for 37 repositories, one repository after the other. A server
error or a dropped connection is tried again three times; at GitHub's rate limit, the
command waits for the reset. A repository that still fails is named, and nothing is
stored for it.
Once the Reading Day has passed, a run skips each repository already read since: after
an interruption or a failure, run the same command again. `--only` reads the named
Students' repositories again, and refuses a login that is not on the roster, or a
Student whose Evidence reading's record exists in the Store. It exits with 1 when a
repository failed or a login was refused.
"""

PATIENT = Retries(waits_after_a_failure=(2, 10, 30), always_waits_for_the_reset=True)


@dataclass(frozen=True)
class Connections:
    github: httpx.Client
    token: TokenFor
    data: Callable[[], GitHubWorkspaceData]
    store: Callable[[], Store]
    sleep: Callable[[float], None] = time.sleep
    now: Callable[[], float] = time.time


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--roster", type=Path, help="a local roster.csv instead of workspace-data's"
    )
    p.add_argument(
        "--out",
        type=Path,
        help="write the files to this folder instead of workspace-data",
    )
    p.add_argument(
        "--gh-token",
        action="store_true",
        help="read the repositories with `gh auth token`",
    )
    p.add_argument("--only", help="comma-separated logins")
    p.add_argument(
        "--roster-only",
        action="store_true",
        help="read the roster's Evidence Projects, not the Store's declarations",
    )


def app_tokens(settings: Settings) -> TokenFor:
    return repository_tokens(
        settings.github_app_id,
        settings.github_app_private_key_base64,
        settings.github_app_installation_id,
        raises_server_errors=True,
    )


def _connections(settings: Settings, gh_token: bool) -> Connections:
    if gh_token:
        token: TokenFor = static_token(
            subprocess.run(
                ["gh", "auth", "token"], capture_output=True, text=True, check=True
            ).stdout.strip()
        )
    else:
        token = app_tokens(settings)
    return Connections(
        github=httpx.Client(base_url=API, timeout=30),
        token=token,
        data=lambda: GitHubWorkspaceData(
            settings.repository,
            installation_token(
                settings.store_app_id,
                settings.store_app_private_key_base64,
                settings.store_app_installation_id,
            ),
            branch=settings.data_branch,
        ),
        store=lambda: GitHubStore.from_settings(settings),
    )


def _with_a_record(store: Store, students: list[Student]) -> list[Student]:
    records = store.records(students)
    return [
        student
        for student, record in zip(students, records, strict=True)
        if record.evidence_record() is not None
    ]


def _log(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


def read_repositories(
    args: argparse.Namespace,
    settings: Settings,
    connections: Connections | None = None,
) -> int:
    uses_the_data_branch = not (args.roster and args.out)
    if uses_the_data_branch:
        settings.require("The Store's data branch", "repository")
    loading = load_course(settings.course_folder)
    if loading.course is None:
        print("\n".join(loading.problems), file=sys.stderr)
        return 1
    course = loading.course
    upstreams = {name: g.upstream for name, g in course.groups.items()}
    to = connections or _connections(settings, args.gh_token)
    data = to.data() if uses_the_data_branch else None

    if args.roster:
        roster = args.roster.read_text(encoding="utf-8")
    else:
        assert data is not None
        raw = data.read("roster.csv")
        assert raw is not None
        roster = raw.decode("utf-8")
    students = list(
        parse_roster(roster, upstreams.keys(), course.roster_names_evidence_projects)
    )
    store = None if args.roster_only and args.out else to.store()
    refused: dict[str, str] = {}
    if args.only:
        named = [login for s in args.only.split(",") if (login := s.strip())]
        students = [s for s in students if s.github_login in named]
        on_the_roster = {s.github_login for s in students}
        refused = {
            login: NOT_ON_THE_ROSTER for login in named if login not in on_the_roster
        }
        if store is not None:
            refused |= {
                s.github_login: REFUSED for s in _with_a_record(store, students)
            }
        students = [s for s in students if s.github_login not in refused]
    found = evidence_projects(students, None if args.roster_only else store, upstreams)

    readings: ReadingStore
    if args.out:
        readings = DirectoryReadings(args.out)
    else:
        assert data is not None
        readings = WorkspaceDataReadings(data)

    def waiting_until(instant: float) -> None:
        until = course.calendar.in_course_time(datetime.fromtimestamp(instant, UTC))
        _log(f"GitHub's rate limit is reached: waiting until {until}")

    reader = RepositoryReader(
        HttpGitHub(to.token, to.github, to.sleep, to.now, PATIENT, waiting_until),
        readings,
        now=lambda: datetime.fromtimestamp(to.now(), UTC),
    )
    result = read_all(
        found.to_read,
        reader,
        _log,
        skip_if_read_since=None if args.only else course.calendar.reading_day_at,
    )
    print(summary(result, found, refused))
    return 1 if result.failures or refused else 0
