from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.content import banding_anchors
from app.course import load_course
from app.evidence_reading import RecordFiles
from app.roster import roster_from_settings
from app.settings import Settings

from .check import check
from .facts import CannotBeBuilt

USAGE = """Checks each Student's question set against the Course folder and their
Evidence reading's record, on the Instructor's machine, and writes a set that
passes: each question that fails is replaced by its fallback question.

    cd backend
    # every file of SETS, one question set per Student, SETS/<login>.json, each
    # Student's record in RECORDS/<login>.json, the sets that pass to OUT
    uv run python -m app.validator SETS --records RECORDS --out OUT
    # only these Students
    uv run python -m app.validator SETS --records RECORDS --out OUT --only ada,grace

A set may say, besides its questions, which points the Evidence Plan promises
("promised"), which point is already settled so that its Competency draws one
question ("settled"), and which points the Self-assessment gives no link for
("without_a_link"). The Banding Anchors are read from the Course folder here only.
It prints each question replaced and each Student whose set cannot be built, with
the reason, and exits with 1 if any cannot.
"""


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.validator",
        description=USAGE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("sets", type=Path)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", help="comma-separated logins; default: every file")
    args = parser.parse_args(argv)
    settings = settings or Settings()
    loading = load_course(settings.course_folder)
    if loading.course is None:
        print("\n".join(loading.problems), file=sys.stderr)
        return 1
    course = loading.course
    roster = {
        s.github_login: s
        for s in roster_from_settings(
            settings, set(course.groups), course.roster_names_evidence_projects
        ).current()
    }
    anchors = banding_anchors(settings.course_folder)
    records = RecordFiles(args.records)
    logins = (
        args.only.split(",")
        if args.only
        else sorted(f.stem for f in args.sets.glob("*.json"))
    )
    args.out.mkdir(parents=True, exist_ok=True)
    lines, failed = [], 0
    for login in logins:
        try:
            student = roster.get(login)
            if student is None:
                raise CannotBeBuilt(f"{login} is not on the Roster")
            file = args.sets / f"{login}.json"
            if not file.is_file():
                raise CannotBeBuilt(f"no file {file.name} in {args.sets}")
            checked = check(
                json.loads(file.read_text(encoding="utf-8")),
                student,
                records.record(login),
                course,
                anchors,
            )
        except (CannotBeBuilt, ValueError) as error:
            failed += 1
            lines.append(f"  {login}: FAILED, {error}")
            continue
        (args.out / f"{login}.json").write_text(
            json.dumps(checked.question_set, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        lines.append(f"  {login}: {len(checked.replaced)} replaced")
        lines += [f"    {r.line()}" for r in checked.replaced]
    print(f"{len(logins) - failed} done, {failed} failed", *lines, sep="\n")
    return 1 if failed else 0
