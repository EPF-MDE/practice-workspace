from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.course import Course, load_course
from app.repository_reading import GitHubWorkspaceData, installation_token
from app.roster import Student, roster_from_settings
from app.settings import Settings
from app.store import GitHubStore

from .copied_readings import copied_readings
from .evidence_records import EvidenceRecords
from .kinds import QUESTION_SETS, PostedKind
from .post import post
from .readings import NoReadings, evidence_records

USAGE = """Writes what the Instructor has for each Student, from one file each, as the
Store's App with that App's key, from the Instructor's machine (ADR-0002).

    cd backend
    # every file of FOLDER, one question set per Student, FOLDER/<login>.json
    uv run python -m app.posting question-sets FOLDER
    # only these Students
    uv run python -m app.posting question-sets FOLDER --only ada,grace
    # writes nothing and says what it would write
    uv run python -m app.posting question-sets FOLDER --dry-run
    # one Evidence reading's record per Student, FOLDER/<login>.json; a Student's
    # first record freezes the readings of workspace-data it rests on; the file
    # lists by path the copied readings it rests on, in "copied_readings", or is
    # {"standing": "...", "nothing_to_read": true} for a Student with no reading;
    # the report, a dry run's too, names each repository `read-repositories` left
    # unread since the Reading Day, which refuses a first record on no copied reading
    uv run python -m app.posting records FOLDER
    # the copied readings of each Student, FOLDER/<login>.json, {"readings": [...]},
    # one per link; each is a new file of workspace-data and changes no earlier one
    uv run python -m app.posting copied-readings FOLDER

Settings come from `app.settings` (this repository's `.env`, or the environment): the
Course folder, the roster from `WORKSPACE_ROSTER_FILE` or else the data branch, and
the Store from `WORKSPACE_STORE_APP_*`, as for `python -m app read-repositories`.
It prints who was done and who failed, with the reason, and exits with 1 if any did.
It paces its writes under GitHub's limits within one run only: after a run for
more than about 200 Students, wait an hour before the next large one.
"""


@dataclass(frozen=True)
class Connections:
    store: Callable[[], GitHubStore]
    data: Callable[[], GitHubWorkspaceData]


def _connections(settings: Settings) -> Connections:
    return Connections(
        store=lambda: GitHubStore.from_settings(settings),
        data=lambda: GitHubWorkspaceData(
            settings.repository,
            installation_token(
                settings.store_app_id,
                settings.store_app_private_key_base64,
                settings.store_app_installation_id,
            ),
            branch=settings.data_branch,
        ),
    )


QUESTION_SETS_KIND, RECORDS_KIND = "question-sets", "records"
COPIED_READINGS_KIND = "copied-readings"
STORED_READINGS_NOT_CHECKED = (
    "The stored readings are not checked: WORKSPACE_REPOSITORY is not set"
)


def _kind(
    name: str,
    course: Course,
    roster: list[Student],
    store: GitHubStore | None,
    data: Callable[[], GitHubWorkspaceData],
) -> PostedKind[Any]:
    if name == QUESTION_SETS_KIND:
        return QUESTION_SETS
    if name == COPIED_READINGS_KIND:
        return copied_readings(course)
    if store is None:
        print(STORED_READINGS_NOT_CHECKED, file=sys.stderr)
        return EvidenceRecords(course, NoReadings())
    return evidence_records(course, store, data(), roster)


def main(
    argv: list[str] | None = None,
    settings: Settings | None = None,
    connections: Connections | None = None,
) -> int:
    p = argparse.ArgumentParser(
        prog="python -m app.posting",
        description=USAGE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "kind", choices=[QUESTION_SETS_KIND, RECORDS_KIND, COPIED_READINGS_KIND]
    )
    p.add_argument("folder", type=Path)
    p.add_argument("--only", help="comma-separated logins; default: every file")
    p.add_argument(
        "--dry-run", action="store_true", help="write nothing, say what would be"
    )
    args = p.parse_args(argv)
    settings = settings or Settings()
    loading = load_course(settings.course_folder)
    if loading.course is None:
        print("\n".join(loading.problems), file=sys.stderr)
        return 1
    roster = list(
        roster_from_settings(
            settings,
            set(loading.course.groups),
            loading.course.roster_names_evidence_projects,
        ).current()
    )
    to = connections or _connections(settings)
    reads_the_store = not args.dry_run or (
        args.kind == RECORDS_KIND and bool(settings.repository)
    )
    store = to.store() if reads_the_store else None
    report = post(
        args.folder,
        _kind(args.kind, loading.course, roster, store, to.data),
        roster,
        None if args.dry_run else store,
        only=args.only.split(",") if args.only else None,
    )
    print("\n".join(report.lines()))
    return report.exit_code
