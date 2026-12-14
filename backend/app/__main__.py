from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from app.course import load_course
from app.evidence_reading import write_records
from app.proposals import trial
from app.repository_reading import read_repositories
from app.settings import Settings
from app.store import Store


def main(
    argv: list[str] | None = None,
    settings: Settings | None = None,
    connections: read_repositories.Connections | None = None,
    store: Callable[[], Store] | None = None,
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
    if arguments.command == read_repositories.NAME:
        return read_repositories.read_repositories(
            arguments, settings or Settings(), connections
        )
    if arguments.command == write_records.NAME:
        return write_records.write_records(arguments, settings or Settings(), store)
    return _verify(arguments.folder)


def _verify(folder: str) -> int:
    problems = load_course(folder).problems
    for problem in problems:
        print(f"✖ {problem}")
    if problems:
        print(f"{folder}: {len(problems)} problem(s)", file=sys.stderr)
        return 1
    print(f"✔ {folder}: the Course folder can be served")
    return 0


if __name__ == "__main__":
    sys.exit(main())
