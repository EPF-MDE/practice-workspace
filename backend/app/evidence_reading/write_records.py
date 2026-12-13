from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from app.course import load_course
from app.roster import Student, roster_from_settings
from app.settings import Settings
from app.store import GitHubStore, Store

from ._internal.record import (
    EvidenceRecord,
    FactsMissing,
    NoRecord,
    NothingToRead,
    Reading,
)
from ._internal.stored import StoredRecords

NAME = "evidence-records"
HELP = "write each Student's Evidence reading record, read from the Store, to a folder"
USAGE = """Writes the Evidence reading's record of each Student, as the Store holds it,
to FOLDER/<login>.json, for the question generator to read on the Instructor's machine:
the levels and Provisional Bands of their latest record, and the facts of the Frozen
readings and Copied readings it rests on, never a later refresh.

    cd backend
    # every Student of the Roster
    uv run python -m app evidence-records FOLDER
    # these Students only
    uv run python -m app evidence-records FOLDER --only ada,grace

Settings come from `app.settings` (this repository's `.env`, or the environment): the
Course folder, the roster from `WORKSPACE_ROSTER_FILE` or else the data branch, and
the Store from `WORKSPACE_STORE_APP_*`, as for `python -m app.posting`.
A Student with no record, or whose record rests on a reading the Store no longer
holds, is named and gets no file, and every other Student is written. A login that is
not on the roster is named too. It exits with 1 when any Student was named.
"""


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument("folder", type=Path, help="where each <login>.json is written")
    p.add_argument("--only", help="comma-separated logins; default: the whole Roster")


def _problem(reading: Reading) -> str | None:
    match reading:
        case NoRecord():
            return f"{reading.login}: no Evidence reading record"
        case FactsMissing():
            return (
                f"{reading.login}: their record rests on readings the Store no "
                f"longer holds: {', '.join(reading.readings)}"
            )
        case EvidenceRecord() | NothingToRead():
            return None


def write_records(
    arguments: argparse.Namespace,
    settings: Settings,
    store: Callable[[], Store] | None = None,
) -> int:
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
    students, problems = _chosen(roster, arguments.only)
    reading = StoredRecords(
        (store or (lambda: GitHubStore.from_settings(settings)))(), lambda: roster
    )
    folder: Path = arguments.folder
    folder.mkdir(parents=True, exist_ok=True)
    for found in reading.records(students):
        file = folder / f"{found.login}.json"
        problem = _problem(found)
        if problem is not None:
            file.unlink(missing_ok=True)
            problems.append(problem)
            continue
        file.write_text(found.model_dump_json(indent=1) + "\n", encoding="utf-8")
        print(f"{found.login}: written")
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


def _chosen(roster: list[Student], only: str | None) -> tuple[list[Student], list[str]]:
    if not only:
        return roster, []
    logins = only.split(",")
    by_login = {s.github_login: s for s in roster}
    return (
        [by_login[login] for login in logins if login in by_login],
        [f"{login}: not on the roster" for login in logins if login not in by_login],
    )
