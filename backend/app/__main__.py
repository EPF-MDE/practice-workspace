from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from app.content import banding_anchor_report
from app.course import load_course
from app.evidence_reading import write_records
from app.proposals import propose_levels, trial
from app.repository_reading import read_repositories
from app.settings import Settings
from app.store import Store


def main(
    argv: list[str] | None = None,
    settings: Settings | None = None,
    connections: read_repositories.Connections | None = None,
    store: Callable[[], Store] | None = None,
    outside: propose_levels.Outside | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog="python -m app")
    commands = parser.add_subparsers(dest="command", required=True)
    verify = commands.add_parser(
        "verify", help="load a Course folder as the Engine does at start"
    )
    verify.add_argument("folder", help="the Course folder")
    read_repositories.add_arguments(
        commands.add_parser(
            read_repositories.NAME,
            help=read_repositories.HELP,
            description=read_repositories.USAGE,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
    )
    trial.add_arguments(
        commands.add_parser(
            trial.NAME,
            help=trial.HELP,
            description=trial.USAGE,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
    )
    propose_levels.add_arguments(
        commands.add_parser(
            propose_levels.NAME,
            help=propose_levels.HELP,
            description=propose_levels.USAGE,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
    )
    write_records.add_arguments(
        commands.add_parser(
            write_records.NAME,
            help=write_records.HELP,
            description=write_records.USAGE,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
    )
    arguments = parser.parse_args(argv)
    if arguments.command == trial.NAME:
        return trial.main(arguments, settings or Settings())
    if arguments.command == propose_levels.NAME:
        return propose_levels.propose_levels(arguments, settings or Settings(), outside)
    if arguments.command == read_repositories.NAME:
        return read_repositories.read_repositories(
            arguments, settings or Settings(), connections
        )
    if arguments.command == write_records.NAME:
        return write_records.write_records(arguments, settings or Settings(), store)
    return _verify(arguments.folder)


def _verify(folder: str) -> int:
    loading = load_course(folder)
    for problem in loading.problems:
        print(f"✖ {problem}")
    if loading.course is None:
        print(f"{folder}: {len(loading.problems)} problem(s)", file=sys.stderr)
        return 1
    course = loading.course
    for note in banding_anchor_report(
        folder,
        [level.id for level in course.scale.levels],
        list(course.groups),
    ):
        print(f"⚠ {note}")
    print(f"✔ {folder}: the Course folder can be served")
    return 0


if __name__ == "__main__":
    sys.exit(main())
