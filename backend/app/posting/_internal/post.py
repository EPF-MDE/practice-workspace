from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from app.roster import Student
from app.store import Payload, Store

from .kinds import EntryKind, Refused
from .pace import Pace

SUFFIX = ".json"


@dataclass
class Report:
    done: dict[str, str] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)

    @property
    def exit_code(self) -> int:
        return 1 if self.failed else 0

    def lines(self) -> list[str]:
        return [
            f"{len(self.done)} done, {len(self.failed)} failed",
            *(f"  {login}: {what}" for login, what in self.done.items()),
            *(f"  {login}: FAILED, {why}" for login, why in self.failed.items()),
        ]


@dataclass(frozen=True)
class _Ready[P: Payload]:
    student: Student
    entry: P


def _prepare[P: Payload](
    folder: Path,
    kind: EntryKind[P],
    roster: dict[str, Student],
    login: str,
) -> _Ready[P]:
    file = folder / f"{login}{SUFFIX}"
    if not file.is_file():
        raise Refused(f"no file {file.name} in {folder}")
    student = roster.get(login)
    if student is None:
        raise Refused(f"{file.name} names nobody on the Roster")
    return _Ready(student, kind.parse(file.read_text(encoding="utf-8"), student))


def post[P: Payload](
    folder: Path,
    kind: EntryKind[P],
    roster: Iterable[Student],
    store: Store | None,
    only: list[str] | None = None,
    pace: Pace | None = None,
) -> Report:
    by_login = {student.github_login: student for student in roster}
    logins = only or sorted(f.stem for f in folder.glob(f"*{SUFFIX}"))
    report = Report()
    ready: list[_Ready[P]] = []
    for login in logins:
        try:
            ready.append(_prepare(folder, kind, by_login, login))
        except Refused as refused:
            report.failed[login] = str(refused)
    pace = pace or Pace()
    for one in ready:
        login, described = one.student.github_login, kind.describe(one.entry)
        if store is None:
            report.done[login] = f"would write a {kind.name}, {described}"
            continue
        pace.before(kind.writes)
        try:
            written = kind.send(store, one.student, one.entry)
        except Refused as refused:
            report.failed[login] = str(refused)
            continue
        except Exception as error:
            report.failed[login] = f"{type(error).__name__}: {error}"
            continue
        report.done[login] = (
            f"{kind.name} version {written.version} written, {described}"
        )
    return report
