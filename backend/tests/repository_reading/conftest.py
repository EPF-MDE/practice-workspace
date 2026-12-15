from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.content import NamedReading, ReadingName
from app.course import CourseBranches, Group, PointsToRead
from app.repository_reading import (
    InMemoryReadings,
    RepositoryReader,
    StudentToRead,
)
from app.repository_reading.recorded import RecordedGitHub
from app.roster import Repository

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)

WILLOW = Repository("example-course/lendly")
CEDAR = Repository("example-course/skywatch")
COURSE_BRANCHES = CourseBranches(
    "course-2026",
    (
        "course-2026",
        "course-2026-fallback-clean-bench",
        "course-2026-fallback-ci",
        "course-2026-fallback-ready-to-deploy",
        "course-2026-fallback-posthog",
    ),
)
DECLARED_LINK = NamedReading(ReadingName.DECLARED_LINK)
POINTS: PointsToRead = {
    "C1": {},
    "C2": {
        "C2.a": NamedReading(ReadingName.JOB_PRESENT, {"job": "architecture"}),
        "C2.b": NamedReading(ReadingName.RED_THEN_GREEN),
        "C2.c": NamedReading(ReadingName.MERGE_RULE),
        "C2.d": NamedReading(
            ReadingName.DEPLOY_AFTER_TESTS, {"deploy": "deploy", "tests": "test"}
        ),
        "C2.e": NamedReading(
            ReadingName.ENVIRONMENTS, {"environments": "staging|production"}
        ),
        "C2.f": DECLARED_LINK,
        "C2.g": DECLARED_LINK,
    },
    "C3": {
        "C3.a": DECLARED_LINK,
        "C3.b": NamedReading(ReadingName.ERROR_IDENTITY, {"tool": "posthog"}),
        "C3.c": DECLARED_LINK,
        "C3.d": DECLARED_LINK,
        "C3.e": NamedReading(
            ReadingName.FIX_IN_PRODUCTION, {"environment": "production"}
        ),
        "C3.f": DECLARED_LINK,
    },
}
GROUPS = {
    "Willow": Group("Willow", "willow", WILLOW, COURSE_BRANCHES, POINTS),
    "Cedar": Group("Cedar", "cedar", CEDAR, COURSE_BRANCHES, POINTS),
}


def to_read(login: str, group: str, evidence_project: str) -> StudentToRead:
    return StudentToRead(
        login,
        group,
        Repository(evidence_project),
        GROUPS[group].upstream,
        COURSE_BRANCHES,
        POINTS,
    )


REPOSITORIES = {
    "empty-repository": to_read("dorothy-cedar", "Cedar", "dorothy-cedar/skywatch"),
    "work-off-default": to_read("rosalind-willow", "Willow", "rosalind-willow/lendly"),
    "deleted-pr-branch": to_read("barbara-willow", "Willow", "barbara-willow/lendly"),
    "placeholder-email": to_read("frances-willow", "Willow", "frances-willow/lendly"),
    "claude-author": to_read("joan-willow", "Willow", "joan-willow/lendly"),
    "fallback-default": to_read("radia-willow", "Willow", "radia-willow/lendly"),
    "both-environments": to_read("emmy-cedar", "Cedar", "emmy-cedar/skywatch"),
}


class Recorded:
    def __init__(self, name: str) -> None:
        self.student = REPOSITORIES[name]
        self.github = RecordedGitHub.load(FIXTURES / f"{name}.json.gz")
        self.readings = InMemoryReadings()
        self.reader = RepositoryReader(self.github, self.readings, now=lambda: NOW)

    def compares(self) -> list[str]:
        return [p for p in self.github.requests if "/compare/" in p]

    def upstream_shas(self) -> dict[str, str]:
        branches = self.github.recording[f"repos/{WILLOW}/branches?per_page=100"]
        return {b["name"]: b["commit"]["sha"] for b in branches["body"]}


@pytest.fixture
def recorded() -> type[Recorded]:
    return Recorded
