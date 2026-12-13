import json
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

import httpx
from conftest import store_on
from courses_under_test import TWO_GROUP_FIXTURE
from fake_github import FakeGitHub

from app.__main__ import main
from app.repository_reading import (
    GitHubWorkspaceData,
    HttpGitHub,
    RepositoryReader,
    WorkspaceDataReadings,
)
from app.repository_reading.read_repositories import Connections
from app.repository_reading.storage import READINGS_DIR
from app.roster import Repository, Student
from app.settings import Settings
from app.store import EvidenceRecordPayload, GitHubStore, ReadingToFreeze, Standing

COURSE = TWO_GROUP_FIXTURE.course
ROSTER = list(TWO_GROUP_FIXTURE.roster(TWO_GROUP_FIXTURE.roster_csv))
ADA, GRACE, MARGARET = ROSTER[0], ROSTER[1], ROSTER[2]
READING_DAY = COURSE.calendar.reading_day_at
BEFORE, AFTER = READING_DAY - timedelta(days=3), READING_DAY + timedelta(hours=9)

Answer = httpx.Response | Exception | KeyboardInterrupt


class Clock:
    def __init__(self, at: datetime) -> None:
        self.at = at
        self.waits: list[float] = []

    def now(self) -> float:
        return self.at.timestamp()

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.at += timedelta(seconds=seconds)


def repository_of(student: Student) -> Repository:
    assert student.evidence_project is not None
    return student.evidence_project


class RosterOnGitHub:
    def __init__(self, at: datetime, students: Iterable[Student]) -> None:
        self.clock = Clock(at)
        self.course_repository = FakeGitHub()
        header, *rows = TWO_GROUP_FIXTURE.roster_csv.splitlines()
        logins = {s.github_login for s in students}
        named = [r for r in rows if r.split(",")[0] in logins]
        self.course_repository.commit_by_hand(
            "workspace-data", "roster.csv", "\r\n".join([header, *named]).encode()
        )
        self.heads: dict[str, str] = {}
        self.first_answers: dict[str, list[Answer]] = {}
        self.requests: list[str] = []

    def answers_first(self, student: Student, *answers: Answer) -> None:
        self.first_answers[repository_of(student)] = list(answers)

    def commits(self, student: Student, sha: str) -> None:
        self.heads[repository_of(student)] = sha

    def has_a_record(self, student: Student, standing: Standing) -> None:
        repository = repository_of(student)
        self.store.send_evidence_record(
            student,
            EvidenceRecordPayload(standing=standing, competencies=[]),
            [ReadingToFreeze(repository, b"{}")],
        )

    @property
    def store(self) -> GitHubStore:
        return store_on(self.course_repository)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.startswith(f"/repos/{self.course_repository.repository}/"):
            return self.course_repository.handle(request)
        self.requests.append(path)
        repository = "/".join(path.split("/")[2:4])
        queued = self.first_answers.get(repository)
        if queued:
            answer = queued.pop(0)
            if isinstance(answer, httpx.Response):
                return answer
            raise answer
        return self._repository(repository, path.split("/", 4)[4:])

    def _repository(self, repository: str, rest: list[str]) -> httpx.Response:
        head = self.heads.get(repository, "a" * 40)
        answers: dict[str, Any] = {
            "": {"default_branch": "main"},
            "branches": [{"name": "main", "commit": {"sha": head}}],
            "pulls": [],
            "deployments": [],
            "actions/runs": {"total_count": 0, "workflow_runs": []},
        }
        found = answers.get("".join(rest))
        return httpx.Response(
            404 if found is None else 200,
            json={"message": "Not Found"} if found is None else found,
        )

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(self._handle),
        )

    def _data(self) -> GitHubWorkspaceData:
        return GitHubWorkspaceData(
            self.course_repository.repository, lambda: "t", client=self._client()
        )

    def the_instances_reader(self) -> RepositoryReader:
        return RepositoryReader(
            HttpGitHub(lambda _: "t", self._client()),
            WorkspaceDataReadings(self._data()),
            now=lambda: self.clock.at,
        )

    def read_repositories(self, *options: str) -> int:
        repository = self.course_repository.repository
        return main(
            ["read-repositories", *options],
            Settings(
                course_folder=str(TWO_GROUP_FIXTURE.folder), repository=repository
            ),
            Connections(
                github=self._client(),
                token=lambda _: "t",
                data=self._data,
                store=lambda: self.store,
                sleep=self.clock.sleep,
                now=self.clock.now,
            ),
        )

    def stored_heads(self) -> dict[str, str]:
        return {
            path.removeprefix(f"{READINGS_DIR}/").split("/")[0]: json.loads(data)[
                "refs"
            ]["branches"]["main"]
            for path, data in self.course_repository.files().items()
            if path.startswith(READINGS_DIR)
        }

    def asked_for(self, student: Student) -> bool:
        return any(f"/repos/{repository_of(student)}" in p for p in self.requests)
