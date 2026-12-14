from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.closing import Scale, plain
from app.content import NamedReading, Point, ReadingName
from app.repository_reading import (
    ChangedFile,
    CompetencyReading,
    Credit,
    Fact,
    LinkCheck,
    PointId,
    RepositoryReading,
    branch_name,
    not_seen,
)
from app.repository_reading.reading import STUDENT, not_read_on_gitlab
from app.roster import Repository
from app.store import GITLAB, Host, PointLevelPayload

NOT_VISIBLE = not_seen(NamedReading(ReadingName.DECLARED_LINK))
CHANGED_FILES_NOT_JUDGED = (
    "These are the files you changed beyond the course's code, per branch and pull "
    "request. "
    "The workspace does not judge them: at the Eval, you explain what they do and why."
)
NOT_READ = (
    "The Repository reading has no rule for this point: your Evidence Plan can say "
    "where it shows, and you show it at the Eval."
)
_NOT_A_ZERO = (
    "This says nothing about your work: what counts is what is read on the Reading Day."
)
UNAVAILABLE = f"Your Evidence Project could not be read just now. {_NOT_A_ZERO}"
NOT_READ_YET = f"Your Evidence Project has not been read yet. {_NOT_A_ZERO}"
UNDECLARED = (
    "You have not declared your Evidence Project yet, and this Course reads nothing "
    "until you do: nothing of your work shows here, which is not a zero. "
    "Declare the repository or the link that holds your evidence, in a closing step."
)
ANOTHER_LINK = (
    "Your Evidence Project is a link that the Practice workspace does not open: it is "
    "read on the Reading Day. Nothing of it shows here, which is not a zero. The "
    "Practice workspace cannot check access to it: try it in a private window."
)
ANOTHER_LINK_POINT = (
    "Not read here: your Evidence Project is a link that the Practice workspace does "
    "not open. It is read on the Reading Day, and this is not a zero."
)
NOTICE = (
    "From the Reading Day, the Instructor reads the project you declare with an AI "
    "tool: what this Evidence Reading finds feeds your Eval and your Feedback "
    "Letter. If you cannot agree to that, keep your Evidence Project instead."
)
PASSWORD_EXAMPLE = (
    "Evidence behind a password cannot be read on the Reading Day: for example an app "
    "deployed behind a login, "
    "a dashboard on your employer's network, or a document shared only inside a "
    "company. "
    "Put what shows it in your Evidence Project instead: screenshots, an export, the "
    "steps to see it."
)
DOCUMENTATION_ADVICE = (
    "Some advice, none of it required: give an index that names, for each point, the "
    "file to open and, in a video, the minute; and keep to about 30 minutes of video "
    "per Competency, with your voice over it. "
    "If your evidence is in several places, give the other links in “What to read”, "
    "beside the branch, folder, pull request or file to read."
)
COPY_NOTICE = (
    "What you share is copied to the Instructor's machine to be read, and deleted once "
    "the grades are final."
)
EXAMPLES = (
    "The Course's resource on Moodle, “C1, C2, C3 in the making”, shows real "
    "evidence for each point."
)
SNAPSHOT_MAX_CHARS = 40_000


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _looked(branches: int, pulls: int) -> str:
    return (
        f"{_count(branches, 'branch', 'branches')}, "
        f"{_count(pulls, 'pull request', 'pull requests')}"
    )


def empty_text(branches: int, pulls: int) -> str:
    return (
        "On your Evidence Project, no branch or pull request changes a file "
        "beyond the course's code "
        f"({_looked(branches, pulls)} read). "
        "What to do next, until the Reading Day: push your work to any branch of your "
        "Evidence Project, open a pull request, or change your Evidence Project in a "
        "closing step. "
        "This is a provisional reading, not a zero."
    )


def not_read_text(host: Host, repository: Repository) -> str:
    if host == GITLAB:
        return not_read_on_gitlab(repository)
    return (
        f"The course GitHub App cannot read `{repository}` yet: nothing of "
        "it shows here, which is not a zero. Grant read-only access, or show your "
        "evidence at the Eval."
    )


class PanelFact(BaseModel):
    point: PointId | None
    text: str
    credited_to: Credit
    link: str | None
    received_from: str | None
    files: list[ChangedFile] = []


class FoundPoint(BaseModel):
    point: PointId
    statement: str | None
    facts: list[PanelFact]
    not_seen: str | None


class NothingFound(BaseModel):
    point: PointId
    statement: str | None
    to_get_there: str | None
    not_seen: str | None


class ReceivedPoint(BaseModel):
    point: PointId
    statement: str | None
    text: str
    facts: list[PanelFact]
    not_seen: str | None


def received_text(credits: list[Credit]) -> str:
    return (
        "Not found in your own work yet: it comes from "
        f"{' and '.join(branch_name(c) for c in credits)}, which you started from. "
        "It counts as found once your own work shows it."
    )


class NotVisible(BaseModel):
    point: str
    statement: str | None
    text: str


AccessStatus = Literal["readable", "not-readable", "gitlab", "not-checkable"]
READABLE_ACCESS: AccessStatus = "readable"
NOT_READABLE_ACCESS: AccessStatus = "not-readable"
GITLAB_ACCESS: AccessStatus = "gitlab"
NOT_CHECKABLE_ACCESS: AccessStatus = "not-checkable"


class Access(BaseModel):
    status: AccessStatus
    message: str
    how_to_make_readable: str | None


class Declaration(BaseModel):
    url: str
    what_to_read: str
    repository: Repository | None
    host: Host
    declares_roster_evidence_project: bool
    declared_at: datetime
    for_every_competency: bool
    access: Access


class DeclarationHelp(BaseModel):
    notice: str = NOTICE
    password_example: str = PASSWORD_EXAMPLE
    documentation_advice: str = DOCUMENTATION_ADVICE
    copy_notice: str = COPY_NOTICE
    examples: str = EXAMPLES


class EvidencePanel(BaseModel):
    competency: str
    evidence_project: Repository | None
    unavailable: str | None
    facts_computed_at: datetime | None
    last_checked_at: datetime | None
    default_branch: str | None
    branches_read: int
    pull_requests_read: int
    empty: bool
    empty_text: str | None
    changed_files: list[PanelFact]
    found: list[FoundPoint]
    nothing_found: list[NothingFound]
    nothing_found_text: str | None
    received: list[ReceivedPoint]
    not_visible: list[NotVisible]
    not_judged: str | None
    declaration: Declaration | None
    help: DeclarationHelp
    link_checks: list[LinkCheck] = []


class CoursePoints:
    def __init__(
        self,
        points: Sequence[Point],
        scale: Scale,
        levels: Mapping[str, PointLevelPayload],
        show_changed_files: bool = False,
    ):
        self._points = {point.id: point for point in points}
        self._first = scale.levels[0].id
        self._top = scale.top.id
        self._levels = levels
        self.show_changed_files = show_changed_files

    def ids(self) -> list[str]:
        return list(self._points)

    def top_level_links(self) -> dict[str, str]:
        return {
            point: link
            for point in self._points
            if (rated := self._levels.get(point)) is not None
            and rated.level == self._top
            and (link := rated.link)
        }

    def statement(self, point: str) -> str | None:
        course_point = self._points.get(point)
        return plain(course_point.statement_html) if course_point else None

    def _reading(self, point: str) -> NamedReading | None:
        course_point = self._points.get(point)
        return course_point.reading if course_point else None

    def not_seen(self, point: str) -> str | None:
        reading = self._reading(point)
        return None if reading is None else not_seen(reading)

    def not_read(self, point: str) -> str:
        reading = self._reading(point)
        if reading is not None and not reading.looks_in_repository:
            return self.not_visible(point)
        return NOT_READ

    def not_visible(self, point: str) -> str:
        course_point = self._points.get(point)
        proof = plain(course_point.proof_html) if course_point else ""
        return f"{NOT_VISIBLE} What shows it: {proof}" if proof else NOT_VISIBLE

    def to_get_there(self, point: str) -> str | None:
        course_point = self._points.get(point)
        if course_point is None:
            return None
        rated = self._levels.get(point)
        written = course_point.to_get_there_html.get(
            rated.level if rated else self._first
        )
        return plain(written) if written else None


def _fact(fact: Fact) -> PanelFact:
    files = fact.detail.get("files") if fact.point is None else None
    return PanelFact(
        point=fact.point,
        text=fact.text,
        credited_to=fact.credited_to,
        link=fact.link,
        received_from=None
        if fact.credited_to == STUDENT
        else branch_name(fact.credited_to),
        files=[ChangedFile.model_validate(f) for f in files if isinstance(f, dict)]
        if isinstance(files, list)
        else [],
    )


def build_panel(
    competency: str,
    points: CoursePoints,
    reading: RepositoryReading,
    declaration: Declaration | None,
) -> EvidencePanel:
    found = reading[competency]
    received = found.received()
    nothing = found.nothing_found
    looked = _looked(reading.branches_read, reading.pull_requests_read)
    return EvidencePanel(
        competency=competency,
        evidence_project=reading.student.evidence_project,
        unavailable=None,
        facts_computed_at=reading.facts_computed_at,
        last_checked_at=reading.last_checked_at,
        default_branch=reading.default_branch,
        branches_read=reading.branches_read,
        pull_requests_read=reading.pull_requests_read,
        empty=reading.empty,
        empty_text=empty_text(reading.branches_read, reading.pull_requests_read)
        if reading.empty
        else None,
        changed_files=[_fact(f) for f in reading.changed_files]
        if points.show_changed_files
        else [],
        found=[
            FoundPoint(
                point=p,
                statement=points.statement(p),
                facts=[_fact(f) for f in found.facts_for(p)],
                not_seen=points.not_seen(p),
            )
            for p in found.points_found()
            if p not in received
        ],
        nothing_found=[
            NothingFound(
                point=p,
                statement=points.statement(p),
                to_get_there=points.to_get_there(p),
                not_seen=points.not_seen(p),
            )
            for p in nothing
        ],
        nothing_found_text=(
            f"Looked for on your Evidence Project ({looked} read), "
            "nothing found yet on some points."
            if nothing
            else None
        ),
        received=[
            ReceivedPoint(
                point=p,
                statement=points.statement(p),
                text=received_text(credits),
                facts=[_fact(f) for f in found.facts_for(p)],
                not_seen=points.not_seen(p),
            )
            for p, credits in received.items()
        ],
        not_visible=[
            NotVisible(
                point=p, statement=points.statement(p), text=points.not_visible(p)
            )
            for p in found.not_visible
        ]
        + _no_entry(points, found),
        not_judged=CHANGED_FILES_NOT_JUDGED if points.show_changed_files else None,
        declaration=declaration,
        help=DeclarationHelp(),
    )


def _no_entry(points: CoursePoints, found: CompetencyReading) -> list[NotVisible]:
    entries = {f.point for f in found.facts} | {
        *found.nothing_found,
        *found.not_visible,
    }
    return [
        NotVisible(point=p, statement=points.statement(p), text=points.not_read(p))
        for p in points.ids()
        if p not in entries
    ]


def undeclared_panel(competency: str) -> EvidencePanel:
    return unavailable_panel(competency, None, None, UNDECLARED)


def unavailable_panel(
    competency: str,
    evidence_project: Repository | None,
    declaration: Declaration | None,
    unavailable: str = UNAVAILABLE,
) -> EvidencePanel:
    return EvidencePanel(
        competency=competency,
        evidence_project=evidence_project,
        unavailable=unavailable,
        facts_computed_at=None,
        last_checked_at=None,
        default_branch=None,
        branches_read=0,
        pull_requests_read=0,
        empty=False,
        empty_text=None,
        changed_files=[],
        found=[],
        nothing_found=[],
        nothing_found_text=None,
        received=[],
        not_visible=[],
        not_judged=None,
        declaration=declaration,
        help=DeclarationHelp(),
    )


def another_link_panel(
    competency: str, points: CoursePoints, declaration: Declaration
) -> EvidencePanel:
    panel = unavailable_panel(competency, None, declaration, ANOTHER_LINK)
    panel.not_visible = [
        NotVisible(point=p, statement=points.statement(p), text=ANOTHER_LINK_POINT)
        for p in points.ids()
    ]
    return panel


def snapshot(panel: EvidencePanel) -> dict[str, Any]:
    data = panel.model_dump(mode="json", exclude={"help"})
    if len(json.dumps(data, ensure_ascii=False)) > SNAPSHOT_MAX_CHARS:
        for fact in data["changed_files"]:
            fact["files"] = []
        data["files_dropped"] = True
    return data
