from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime

from ._internal.cached_github import _CachedGitHub
from ._internal.link_check import LinkChecks
from ._internal.one_reading import _Reading
from ._internal.rules import _ref_shas
from .github import GitHub
from .link_check import LinkCheck
from .reading import (
    RepositoryReading,
    StudentToRead,
)
from .storage import ReadingStore

logger = logging.getLogger("app.repository_reading")


class RepositoryReader:
    def __init__(
        self,
        github: GitHub,
        readings: ReadingStore,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self._github = _CachedGitHub(github)
        self.readings = readings
        self.now = now

    def read(self, student: StudentToRead) -> RepositoryReading:
        stored = self.stored(student)
        if stored is not None:
            return stored
        return self.read_now(student)

    def refresh(self, student: StudentToRead) -> RepositoryReading:
        stored = self.stored(student)
        if stored is None:
            return self.read_now(student)
        branches, pulls = _ref_shas(*self._github.list_refs(student))
        if branches == stored.refs.get("branches") and pulls == stored.refs.get(
            "pulls"
        ):
            fresh = replace(stored, last_checked_at=self.now())
            self.readings.save(fresh, changed=False)
            return fresh
        return self.read_now(student, previous=stored)

    def last_checked_at(self, student: StudentToRead) -> datetime | None:
        found = self.readings.load(student)
        return None if found is None else found.last_checked_at

    def stored(self, student: StudentToRead) -> RepositoryReading | None:
        found = self.readings.load(student)
        if found is None or not found.made_for_the_points_of(student):
            return None
        return found

    def read_now(
        self, student: StudentToRead, previous: RepositoryReading | None = None
    ) -> RepositoryReading:
        started, calls = time.monotonic(), self._github.calls()
        reading = _Reading(self._github, self.now, student, previous).run()
        self.readings.save(reading, changed=True)
        logger.info(
            "Repository reading of %s finished",
            student.login,
            extra={
                "event": "repository_reading_finished",
                "login": student.login,
                "duration_ms": round((time.monotonic() - started) * 1000),
                "github_calls": self._github.calls() - calls,
            },
        )
        return reading

    def check_links(
        self, student: StudentToRead, links: Mapping[str, str], reading_day: datetime
    ) -> list[LinkCheck]:
        return LinkChecks(self._github, student, reading_day).check(links)
