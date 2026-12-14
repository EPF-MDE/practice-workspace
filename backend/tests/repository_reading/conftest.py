from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.course import CourseBranches, Group
from app.repository_reading import InMemoryReadings, RepositoryReader, StudentToRead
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
GROUPS = {
    "Willow": Group("Willow", "willow", WILLOW, COURSE_BRANCHES),
    "Cedar": Group("Cedar", "cedar", CEDAR, COURSE_BRANCHES),
}


def to_read(login: str, group: str, evidence_project: str) -> StudentToRead:
    return StudentToRead(
        login,
        group,
        Repository(evidence_project),
        GROUPS[group].upstream,
        COURSE_BRANCHES,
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


@pytest.fixture
def recorded() -> type[Recorded]:
    return Recorded
