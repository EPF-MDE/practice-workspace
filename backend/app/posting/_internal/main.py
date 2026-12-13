from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from app.course import load_course
from app.roster import roster_from_settings
from app.settings import Settings
from app.store import GitHubStore

from .kinds import QUESTION_SETS, EntryKind
from .post import post

USAGE = """Writes one Store entry per Student, from one file each, as the Store's App
with that App's key, from the Instructor's machine (ADR-0002).

    cd backend
    # every file of FOLDER, one question set per Student, FOLDER/<login>.json
    uv run python -m app.posting question-sets FOLDER
    # only these Students
    uv run python -m app.posting question-sets FOLDER --only ada,grace
    # writes nothing and says what it would write
    uv run python -m app.posting question-sets FOLDER --dry-run

Settings come from `app.settings` (this repository's `.env`, or the environment): the
Course folder, the roster from `WORKSPACE_ROSTER_FILE` or else the data branch, and
the Store from `WORKSPACE_STORE_APP_*`, as for the Repository reading's batch.
It prints who was done and who failed, with the reason, and exits with 1 if any did.
It paces its writes under GitHub's limits within one run only: after a run for
more than about 200 Students, wait an hour before the next large one.
"""

KINDS: dict[str, EntryKind[Any]] = {"question-sets": QUESTION_SETS}


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m app.posting",
        description=USAGE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("kind", choices=sorted(KINDS))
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
    roster = roster_from_settings(
        settings,
        set(loading.course.groups),
        loading.course.roster_names_evidence_projects,
    ).current()
    report = post(
        args.folder,
        KINDS[args.kind],
        roster,
        None if args.dry_run else GitHubStore.from_settings(settings),
        only=args.only.split(",") if args.only else None,
    )
    print("\n".join(report.lines()))
    return report.exit_code
