from __future__ import annotations

from collections.abc import Mapping

from app.course import Course
from app.repository_reading import WorkspaceDataReadings
from app.repository_reading.batch import EvidenceProjects, evidence_projects
from app.repository_reading.storage import WorkspaceData, encode
from app.roster import Repository, Student
from app.store import Store

from .evidence_records import EvidenceRecords, StoredReading


class DataBranchReadings:
    def __init__(
        self,
        store: Store,
        data: WorkspaceData,
        upstreams: Mapping[str, Repository | None],
        roster: list[Student],
    ) -> None:
        self._store, self._upstreams, self._roster = store, upstreams, roster
        self._readings = WorkspaceDataReadings(data)
        self._projects: EvidenceProjects | None = None
        self._found: dict[str, dict[Repository, StoredReading | None]] = {}

    def of(self, student: Student) -> dict[Repository, StoredReading | None]:
        login = student.github_login
        if login not in self._found:
            self._found[login] = self._load(student)
        return self._found[login]

    def _load(self, student: Student) -> dict[Repository, StoredReading | None]:
        if self._projects is None:
            self._projects = evidence_projects(
                self._roster, self._store, self._upstreams
            )
        found: dict[Repository, StoredReading | None] = {}
        for to_read in self._projects.to_read:
            if to_read.login != student.github_login:
                continue
            reading = self._readings.load(to_read)
            found[to_read.evidence_project] = (
                None
                if reading is None
                else StoredReading(
                    to_read.evidence_project, reading.last_checked_at, encode(reading)
                )
            )
        return found


class NoReadings:
    def of(self, student: Student) -> dict[Repository, StoredReading | None]:
        return {}


def evidence_records(
    course: Course, store: Store, data: WorkspaceData, roster: list[Student]
) -> EvidenceRecords:
    upstreams = {name: group.upstream for name, group in course.groups.items()}
    return EvidenceRecords(course, DataBranchReadings(store, data, upstreams, roster))
