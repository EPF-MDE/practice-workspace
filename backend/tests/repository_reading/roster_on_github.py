import base64
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

import httpx
import pytest
from conftest import store_on
from courses_under_test import TWO_GROUP_FIXTURE
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fake_github import FakeGitHub

from app.__main__ import main
from app.repository_reading import (
    GitHubWorkspaceData,
    HttpGitHub,
    RepositoryReader,
    StudentToRead,
    WorkspaceDataReadings,
    repository_tokens,
)
from app.repository_reading.github import TokenFor
from app.repository_reading.read_repositories import Connections, app_tokens
from app.roster import Repository, Student
from app.settings import Settings
from app.store import EvidenceRecordPayload, GitHubStore, ReadingToFreeze, Standing

COURSE = TWO_GROUP_FIXTURE.course
ROSTER = list(TWO_GROUP_FIXTURE.roster(TWO_GROUP_FIXTURE.roster_csv))
ADA, GRACE, MARGARET = ROSTER[0], ROSTER[1], ROSTER[2]
READING_DAY = COURSE.calendar.reading_day_at
BEFORE, AFTER = READING_DAY - timedelta(days=3), READING_DAY + timedelta(hours=9)

OWN_INSTALLATION = 9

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
        self.only_the_app_reads: set[str] = set()
        self.token: TokenFor = lambda _: "t"
        self.instances_token: TokenFor = self.token

    def read_as_the_app(self, monkeypatch: pytest.MonkeyPatch) -> None:
        client = self._client()
        monkeypatch.setattr(httpx, "get", client.get)
        monkeypatch.setattr(httpx, "post", client.post)
        pem = rsa.generate_private_key(65537, 2048).private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        settings = Settings(
            github_app_id="123",
            github_app_private_key_base64=base64.b64encode(pem).decode(),
            github_app_installation_id="1",
        )
        self.token = app_tokens(settings)
        self.instances_token = repository_tokens(
            settings.github_app_id,
            settings.github_app_private_key_base64,
            settings.github_app_installation_id,
        )

    def installs_the_app(self, student: Student) -> None:
        self.only_the_app_reads.add(repository_of(student))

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

    def has_nothing_to_read(self, student: Student) -> None:
        record = {"standing": Standing.PROPOSED, "nothing_to_read": True}
        self.store.send_evidence_record(
            student, EvidenceRecordPayload.model_validate(record), []
        )

    @property
    def store(self) -> GitHubStore:
        return store_on(self.course_repository)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.startswith(f"/repos/{self.course_repository.repository}/"):
            return self.course_repository.handle(request)
        if path.startswith("/app/installations/"):
            return httpx.Response(201, json={"token": path.split("/")[3]})
        self.requests.append(path)
        repository = "/".join(path.split("/")[2:4])
        queued = self.first_answers.get(repository)
        if queued:
            answer = queued.pop(0)
            if isinstance(answer, httpx.Response):
                return answer
            raise answer
        rest = path.split("/", 4)[4:]
        if repository in self.only_the_app_reads:
            if rest == ["installation"]:
                return httpx.Response(200, json={"id": OWN_INSTALLATION})
            if request.headers["Authorization"] != f"Bearer {OWN_INSTALLATION}":
                return httpx.Response(404, json={"message": "Not Found"})
        return self._repository(repository, rest)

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
            HttpGitHub(self.instances_token, self._client()),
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
                token=self.token,
                data=self._data,
                store=lambda: self.store,
                sleep=self.clock.sleep,
                now=self.clock.now,
            ),
        )

    def stored_heads(self) -> dict[str, str]:
        readings = WorkspaceDataReadings(self._data())
        stored = {
            student.github_login: readings.load(
                StudentToRead.for_student(
                    student, repository_of(student), COURSE.groups[student.group]
                )
            )
            for student in ROSTER
        }
        return {
            login: reading.refs["branches"]["main"]
            for login, reading in stored.items()
            if reading is not None
        }

    def asked_for(self, student: Student) -> bool:
        return any(f"/repos/{repository_of(student)}" in p for p in self.requests)
