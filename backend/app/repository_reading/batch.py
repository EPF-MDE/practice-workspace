"""The batch reading the Instructor runs before each session: every Student's Evidence
Projects, one file per Student and repository, each read once for the Competencies
that use it.

    cd backend
    # reads all repositories, one commit on workspace-data
    uv run python -m app.repository_reading.batch
    # a dry run: the files go to DIR
    uv run python -m app.repository_reading.batch --out DIR
    # repositories read with `gh auth token`
    uv run python -m app.repository_reading.batch --gh-token ...
    # the roster's Evidence Projects only, without reading the Store
    uv run python -m app.repository_reading.batch --roster-only ...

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
About 3,700 requests for 37 repositories; a repository that fails is named and the
others are still written.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from app.course import COMPETENCIES, load_course
from app.roster import Repository, Student, parse_roster
from app.settings import Settings
from app.store import GITLAB, GitHubStore, Store

from .github import (
    HttpGitHub,
    TokenFor,
    installation_token,
    repository_tokens,
    static_token,
)
from .reader import RepositoryReader
from .reading import RepositoryReading, StudentToRead, not_read_on_gitlab
from .storage import (
    DirectoryReadings,
    GitHubWorkspaceData,
    InMemoryReadings,
    WorkspaceData,
    encode,
    reading_path,
)

Upstreams = Mapping[str, Repository | None]
OTHER_LINK = "not a repository: the Repository reading does not read this link"
NOT_DECLARED = "not declared: no Evidence Project to read"


@dataclass
class EvidenceProjects:
    to_read: list[StudentToRead] = field(default_factory=list)
    read_for: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    gitlab: dict[tuple[str, Repository], list[str]] = field(default_factory=dict)
    other_links: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    not_declared: dict[str, list[str]] = field(default_factory=dict)

    def add(
        self,
        student: Student,
        competency: str,
        evidence_project: Repository | None,
        upstream: Repository | None,
    ) -> None:
        if evidence_project is None:
            self.not_declared.setdefault(student.github_login, []).append(competency)
            return
        to_read = StudentToRead.for_student(student, evidence_project, upstream)
        if to_read.key not in self.read_for:
            self.to_read.append(to_read)
        self.read_for.setdefault(to_read.key, []).append(competency)

    def add_gitlab(
        self, student: Student, competency: str, project: Repository
    ) -> None:
        self.gitlab.setdefault((student.github_login, project), []).append(competency)

    def add_other_link(self, student: Student, competency: str, link: str) -> None:
        self.other_links.setdefault((student.github_login, link), []).append(competency)


def evidence_projects(
    students: list[Student], store: Store | None, upstreams: Upstreams
) -> EvidenceProjects:
    found = EvidenceProjects()
    records = [None] * len(students) if store is None else store.records(students)
    for student, record in zip(students, records, strict=True):
        upstream = upstreams[student.group]
        for competency in COMPETENCIES:
            declared = None if record is None else record.declaration(competency)
            if declared is None:
                found.add(student, competency, student.evidence_project, upstream)
            elif declared.repository_path is None:
                found.add_other_link(student, competency, declared.url)
            elif declared.host == GITLAB:
                found.add_gitlab(student, competency, declared.repository_path)
            else:
                found.add(student, competency, declared.repository_path, upstream)
    return found


def _label(student: StudentToRead) -> str:
    return f"{student.login}, {student.evidence_project}"


@dataclass
class BatchResult:
    readings: dict[str, RepositoryReading] = field(default_factory=dict)
    failures: dict[str, str] = field(default_factory=dict)


def _silent(line: str) -> None:
    pass


def read_all(
    students: list[StudentToRead],
    reader: RepositoryReader,
    log: Callable[[str], None] = _silent,
) -> BatchResult:
    result = BatchResult()
    for s in students:
        try:
            reading = reader.read_now(s)
        except Exception as e:
            result.failures[_label(s)] = f"{type(e).__name__}: {e}"
            log(f"{_label(s)}: FAILED {result.failures[_label(s)]}")
            continue
        result.readings[_label(s)] = reading
        log(
            f"{_label(s)}: {reading.branches_read} branches, "
            f"{reading.pull_requests_read} pull requests, "
            f"{sum(len(c.facts) for c in reading.competencies.values())} facts"
        )
    return result


def run_batch(
    students: list[StudentToRead],
    reader: RepositoryReader,
    data: WorkspaceData,
    log: Callable[[str], None] = _silent,
) -> BatchResult:
    result = read_all(students, reader, log)
    if result.readings:
        data.write(
            {reading_path(r.student): encode(r) for r in result.readings.values()},
            f"data: batch reading of {len(result.readings)} repositories",
        )
    return result


def _for(competencies: list[str]) -> str:
    return f"for {', '.join(competencies)}"


def summary(result: BatchResult, found: EvidenceProjects) -> str:
    return (
        f"{len(result.readings)} repositories read, {len(result.failures)} failed"
        + "".join(
            f"\n  {_label(r.student)}: read {_for(found.read_for[r.student.key])}"
            for r in result.readings.values()
            if r.student.key in found.read_for
        )
        + "".join(f"\n  {k}: {v}" for k, v in result.failures.items())
        + "".join(
            f"\n  {login}, {project} {_for(cs)}: {not_read_on_gitlab(project)}"
            for (login, project), cs in found.gitlab.items()
        )
        + "".join(
            f"\n  {login}, {link} {_for(cs)}: {OTHER_LINK}"
            for (login, link), cs in found.other_links.items()
        )
        + "".join(
            f"\n  {login} {_for(cs)}: {NOT_DECLARED}"
            for login, cs in found.not_declared.items()
        )
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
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
    args = p.parse_args(argv)
    settings = Settings()
    uses_the_data_branch = not (args.roster and args.out)
    if uses_the_data_branch:
        settings.require("The Store's data branch", "repository")
    loading = load_course(settings.course_folder)
    if loading.course is None:
        print("\n".join(loading.problems), file=sys.stderr)
        return 1
    upstreams = {name: g.upstream for name, g in loading.course.groups.items()}

    if args.gh_token:
        token: TokenFor = static_token(
            subprocess.run(
                ["gh", "auth", "token"], capture_output=True, text=True, check=True
            ).stdout.strip()
        )
    else:
        token = repository_tokens(
            settings.github_app_id,
            settings.github_app_private_key_base64,
            settings.github_app_installation_id,
        )
    store = None
    if uses_the_data_branch:
        store = GitHubWorkspaceData(
            settings.repository,
            installation_token(
                settings.store_app_id,
                settings.store_app_private_key_base64,
                settings.store_app_installation_id,
            ),
            branch=settings.data_branch,
        )

    if args.roster:
        roster = args.roster.read_text(encoding="utf-8")
    else:
        assert store is not None
        raw = store.read("roster.csv")
        assert raw is not None
        roster = raw.decode("utf-8")
    roster_rows = list(
        parse_roster(
            roster, upstreams.keys(), loading.course.roster_names_evidence_projects
        )
    )
    if args.only:
        wanted = set(args.only.split(","))
        roster_rows = [s for s in roster_rows if s.github_login in wanted]
    found = evidence_projects(
        roster_rows,
        None if args.roster_only else GitHubStore.from_settings(settings),
        upstreams,
    )
    students = found.to_read

    github = HttpGitHub(token)
    reader = RepositoryReader(github, InMemoryReadings())

    def log(line: str) -> None:
        print(line, file=sys.stderr, flush=True)

    if args.out:
        result = read_all(students, reader, log)
        out = DirectoryReadings(args.out)
        for reading in result.readings.values():
            out.save(reading)
    else:
        assert store is not None
        result = run_batch(students, reader, store, log)
    print(summary(result, found))
    return 1 if result.failures else 0


if __name__ == "__main__":
    sys.exit(main())
