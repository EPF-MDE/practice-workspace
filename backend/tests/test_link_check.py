from __future__ import annotations

from dataclasses import replace
from typing import Any

import httpx
import pytest
from conftest import MakeClient, sign_in
from courses_under_test import CourseFolder, OnTheRoster
from fastapi.testclient import TestClient
from test_evidence_project_reading import reading_of

from app.evidence_panel import FakeAccessCheck
from app.repository_reading import (
    HttpGitHub,
    InMemoryReadings,
    RepositoryReader,
    Response,
    static_token,
)
from app.store import InMemoryStore

C1 = "/api/competencies/C1"
BEFORE = "2030-06-01T10:00:00Z"
AFTER = "2030-07-05T10:00:00Z"
CHECKS = ("exists", "on_the_evidence_project", "own_work", "before_the_reading_day")
VERIFIED = "verified"
NOT_VERIFIED = "not-verified"
COURSE_HEAD = "c0ffee"
COURSE_README = "blob-of-the-course-readme"
STARTER = [
    {"name": "Dockerfile", "sha": "course-dockerfile"},
    {"name": "app.py", "sha": "course-app"},
]


def commit(sha: str, author: str | None, date: str) -> dict[str, Any]:
    return {
        "sha": sha,
        "author": None if author is None else {"login": author},
        "commit": {"committer": {"date": date}},
    }


class ProjectOnGitHub:
    def __init__(self, student: OnTheRoster) -> None:
        assert student.evidence_project and student.upstream
        project, upstream = student.evidence_project, student.upstream
        login = student.github_login
        self.calls: list[str] = []
        self.answers: dict[str, Any] = {
            f"repos/{project}/branches?per_page=100": [
                {"name": "main", "commit": {"sha": "own-head"}},
                {"name": "feature/oven", "commit": {"sha": "oven-head"}},
            ],
            f"repos/{project}/contents/src/oven.py?ref=main": {"sha": "own-blob"},
            f"repos/{project}/commits?sha=main&path=src/oven.py&per_page=1": [
                commit("own", login, BEFORE)
            ],
            f"repos/{project}/contents/src/bread.py?ref=feature/oven": {"sha": "b"},
            f"repos/{project}/commits?sha=feature/oven&path=src/bread.py&per_page=1": [
                commit("bread", login, BEFORE)
            ],
            f"repos/{project}/contents/README.md?ref=main": {"sha": COURSE_README},
            f"repos/{project}/commits?sha=main&path=README.md&per_page=1": [
                commit("squashed-course-branch", login, BEFORE)
            ],
            f"repos/{project}/contents/docs/setup.md?ref=main": {"sha": "setup"},
            f"repos/{project}/commits?sha=main&path=docs/setup.md&per_page=1": [
                commit("by-the-instructor", "the-instructor", BEFORE)
            ],
            f"repos/{project}/contents/starter?ref=main": STARTER[::-1],
            f"repos/{project}/commits?sha=main&path=starter&per_page=1": [
                commit("merged-the-course-branch", login, BEFORE)
            ],
            f"repos/{project}/contents/src?ref=main": [
                {"name": "oven.py", "sha": "own-blob"}
            ],
            f"repos/{project}/commits?sha=main&path=src&per_page=1": [
                commit("own", login, BEFORE)
            ],
            f"repos/{project}/commits/late": commit("late", login, AFTER),
            f"repos/{project}/pulls/3": {"head": {"sha": "pull-head"}},
            f"repos/{project}/commits/pull-head": commit("pull-head", login, BEFORE),
            f"repos/{upstream}": {"default_branch": "course-2026"},
            f"repos/{upstream}/branches?per_page=100": [
                {"name": "course-2026", "commit": {"sha": COURSE_HEAD}}
            ],
            f"repos/{upstream}/contents/README.md?ref={COURSE_HEAD}": {
                "sha": COURSE_README
            },
            f"repos/{upstream}/contents/starter?ref={COURSE_HEAD}": STARTER,
            f"repos/{upstream}/contents/src?ref={COURSE_HEAD}": [
                {"name": "oven.py", "sha": "course-oven"}
            ],
        }

    def get(self, path: str) -> Response:
        self.calls.append(path)
        if path in self.answers:
            return Response(200, self.answers[path])
        return Response(404, {"message": "Not Found"})


def signed_in(
    make_client: MakeClient,
    course: CourseFolder,
    github: Any,
    store: InMemoryStore | None = None,
) -> TestClient:
    student = course.student
    readings = InMemoryReadings()
    assert student.evidence_project
    readings.save(
        replace(
            reading_of(student, student.evidence_project, "stored"),
            made_for=course.course.groups[student.group].readings,
        )
    )
    client = make_client(
        repository_reading=RepositoryReader(github, readings),
        access_check=FakeAccessCheck(),
        store=store or InMemoryStore(),
    )
    sign_in(client, student.github_id)
    return client


def rate_at_the_top(client: TestClient, link: str) -> None:
    assert client.post(
        f"{C1}/self-assessment",
        json={"levels": {"C1.a": {"level": "done", "link": link}}},
    ).is_success


def checks_of(client: TestClient, link: str) -> dict[str, str]:
    rate_at_the_top(client, link)
    panel = client.get(f"{C1}/evidence-panel")
    assert panel.status_code == 200
    (check,) = panel.json()["link_checks"]
    assert (check["point"], check["link"]) == ("C1.a", link)
    return {name: check[name] for name in CHECKS}


def every(verification: str) -> dict[str, str]:
    return dict.fromkeys(CHECKS, verification)


def on_the_project(student: OnTheRoster, rest: str) -> str:
    return f"https://github.com/{student.evidence_project}/{rest}"


@pytest.mark.parametrize(
    "rest",
    [
        "blob/main/src/oven.py#L3",
        "blob/feature/oven/src/bread.py",
        "tree/main/src",
        "pull/3/files",
    ],
    ids=[
        "a file",
        "a file on a branch named with a slash",
        "a folder the Student changed",
        "a pull request",
    ],
)
def test_the_students_own_work_on_their_evidence_project_is_verified_four_times(
    make_client: MakeClient, course: CourseFolder, student: OnTheRoster, rest: str
) -> None:
    client = signed_in(make_client, course, ProjectOnGitHub(student))

    assert checks_of(client, on_the_project(student, rest)) == every(VERIFIED)


def test_a_link_to_nothing_on_the_evidence_project_does_not_exist(
    make_client: MakeClient, course: CourseFolder, student: OnTheRoster
) -> None:
    client = signed_in(make_client, course, ProjectOnGitHub(student))

    checks = checks_of(client, on_the_project(student, "blob/main/nowhere.md"))

    assert checks == every(NOT_VERIFIED) | {"on_the_evidence_project": VERIFIED}


def test_work_dated_after_the_reading_day_is_not_verified_as_before_it(
    make_client: MakeClient, course: CourseFolder, student: OnTheRoster
) -> None:
    client = signed_in(make_client, course, ProjectOnGitHub(student))

    checks = checks_of(client, on_the_project(student, "commit/late"))

    assert checks == every(VERIFIED) | {"before_the_reading_day": NOT_VERIFIED}


@pytest.mark.parametrize(
    "rest",
    ["blob/main/README.md", "tree/main/starter", "blob/main/docs/setup.md"],
    ids=[
        "a file unchanged from a course branch",
        "a folder unchanged from a course branch",
        "a file last changed by someone else",
    ],
)
def test_work_that_is_not_the_students_own_is_not_verified_as_theirs(
    make_client: MakeClient, course: CourseFolder, student: OnTheRoster, rest: str
) -> None:
    client = signed_in(make_client, course, ProjectOnGitHub(student))

    checks = checks_of(client, on_the_project(student, rest))

    assert checks == every(VERIFIED) | {"own_work": NOT_VERIFIED}


@pytest.mark.parametrize(
    "link",
    [
        "https://github.com/someone-else/bakery/blob/main/src/oven.py",
        "https://gitlab.com/ada/bakery/-/blob/main/src/oven.py",
        "https://drive.example/folder/oven.mp4",
    ],
    ids=["another repository", "GitLab", "another host"],
)
def test_a_link_elsewhere_is_never_opened_and_nothing_of_it_is_verified(
    make_client: MakeClient, course: CourseFolder, student: OnTheRoster, link: str
) -> None:
    github = ProjectOnGitHub(student)
    client = signed_in(make_client, course, github)

    checks = checks_of(client, link)

    assert checks == every(NOT_VERIFIED)
    assert github.calls == []


def test_a_link_on_the_evidence_project_the_check_cannot_read_is_never_opened(
    make_client: MakeClient, course: CourseFolder, student: OnTheRoster
) -> None:
    github = ProjectOnGitHub(student)
    client = signed_in(make_client, course, github)

    checks = checks_of(client, on_the_project(student, "actions/runs/42"))

    assert checks == every(NOT_VERIFIED)
    assert github.calls == []


def failing_github(answer: httpx.Response) -> HttpGitHub:
    return HttpGitHub(
        static_token("a-token"),
        client=httpx.Client(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(lambda request: answer),
        ),
        sleep=lambda seconds: None,
    )


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(502, json={"message": "Bad Gateway"}),
        httpx.Response(
            403,
            json={"message": "API rate limit exceeded"},
            headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "0"},
        ),
    ],
    ids=["GitHub failing", "GitHub at its rate limit"],
)
def test_when_github_cannot_answer_the_panel_answers_and_nothing_is_verified(
    make_client: MakeClient,
    course: CourseFolder,
    student: OnTheRoster,
    answer: httpx.Response,
) -> None:
    client = signed_in(make_client, course, failing_github(answer))

    checks = checks_of(client, on_the_project(student, "blob/main/src/oven.py"))

    assert checks == every(NOT_VERIFIED)


def test_the_check_refuses_nothing_changes_no_level_and_writes_nothing(
    make_client: MakeClient, course: CourseFolder, student: OnTheRoster
) -> None:
    store = InMemoryStore()
    client = signed_in(make_client, course, ProjectOnGitHub(student), store)
    elsewhere = "https://drive.example/folder/oven.mp4"
    rate_at_the_top(client, elsewhere)
    writes = store.writes

    assert client.get(f"{C1}/evidence-panel").json()["link_checks"][0] == {
        "point": "C1.a",
        "link": elsewhere,
        **every(NOT_VERIFIED),
    }
    client.post(f"{C1}/evidence-panel/refresh")

    assert store.writes == writes
    levels = client.get(C1).json()["self_assessment"]["levels"]
    assert (levels["C1.a"]["level"], levels["C1.a"]["link"]) == ("done", elsewhere)
    rate_at_the_top(client, on_the_project(student, "blob/main/nowhere.md"))


def test_a_point_below_the_top_level_has_no_link_check(
    make_client: MakeClient, course: CourseFolder, student: OnTheRoster
) -> None:
    github = ProjectOnGitHub(student)
    client = signed_in(make_client, course, github)
    client.post(
        f"{C1}/self-assessment",
        json={
            "levels": {
                "C1.a": {
                    "level": "understand",
                    "link": on_the_project(student, "blob/main/src/oven.py"),
                }
            }
        },
    )

    assert client.get(f"{C1}/evidence-panel").json()["link_checks"] == []
    assert github.calls == []
