import base64
import json
from pathlib import Path

import httpx
import pytest
from courses_under_test import READS_NOTHING_FIXTURE
from workspace_data_in_memory import WorkspaceDataInMemory

from app.__main__ import main
from app.course import Group
from app.repository_reading import (
    GitHubWorkspaceData,
    RepositoryReader,
    StudentToRead,
    WorkspaceDataReadings,
)
from app.repository_reading.batch import (
    BatchResult,
    evidence_projects,
    read_all,
    summary,
)
from app.repository_reading.recorded import RecordedGitHub
from app.roster import Repository, parse_roster
from app.settings import ConfigurationError
from app.store import DeclarationPayload, InMemoryStore

from .conftest import CEDAR, FIXTURES, GROUPS, NOW, REPOSITORIES, WILLOW

ROSTER = (
    "github_login,github_id,name,group,evidence_project\r\n"
    "dorothy-cedar,1,A,Cedar,dorothy-cedar/skywatch\r\n"
    "radia-willow,2,B,Willow,radia-willow/lendly\r\n"
    "barbara-willow,3,C,Willow,barbara-willow/lendly\r\n"
)
UPSTREAMS = {"Willow": WILLOW, "Cedar": CEDAR}
ORCHARD = {"Orchard": Group("Orchard", "orchard", None)}
FOR_EVERY_COMPETENCY = None


def recorded_github(*names: str) -> RecordedGitHub:
    return RecordedGitHub.load(*(FIXTURES / f"{n}.json.gz" for n in names))


def roster_students(csv_text: str) -> list[StudentToRead]:
    return evidence_projects(
        list(parse_roster(csv_text, UPSTREAMS, names_evidence_projects=True)),
        InMemoryStore(),
        GROUPS,
    ).to_read


def test_the_roster_gives_each_students_evidence_project() -> None:
    students = roster_students(ROSTER)
    assert [s.evidence_project for s in students] == [
        "dorothy-cedar/skywatch",
        "radia-willow/lendly",
        "barbara-willow/lendly",
    ]
    assert students[1].upstream == "example-course/lendly"


def test_a_declared_evidence_project_is_read_instead_and_a_gitlab_one_is_named() -> (
    None
):
    dorothy, radia, barbara = parse_roster(
        ROSTER, UPSTREAMS, names_evidence_projects=True
    )
    store = InMemoryStore()
    store.send_declaration(
        radia,
        FOR_EVERY_COMPETENCY,
        DeclarationPayload(
            url="https://github.com/radia/notes",
            what_to_read="n",
            repository_path="radia/notes",
            host="github",
            access_when_declared="readable",
        ),
    )
    store.send_declaration(
        barbara,
        FOR_EVERY_COMPETENCY,
        DeclarationPayload(
            url="https://gitlab.com/b/api",
            what_to_read="n",
            repository_path="b/api",
            host="gitlab",
            access_when_declared="gitlab",
        ),
    )

    found = evidence_projects([dorothy, radia, barbara], store, GROUPS)

    assert [(s.login, s.evidence_project) for s in found.to_read] == [
        ("dorothy-cedar", "dorothy-cedar/skywatch"),
        ("radia-willow", "radia/notes"),
    ]
    assert found.gitlab == {("barbara-willow", "b/api"): ["C1", "C2", "C3"]}

    store.withdraw_declaration(radia, FOR_EVERY_COMPETENCY)
    found = evidence_projects([radia], store, GROUPS)
    assert found.to_read[0].evidence_project == "radia-willow/lendly"


def test_another_link_is_named_among_those_not_read_and_never_as_not_declared() -> None:
    _, radia, _ = parse_roster(ROSTER, UPSTREAMS, names_evidence_projects=True)
    store = InMemoryStore()
    store.send_declaration(
        radia,
        "C2",
        DeclarationPayload(
            url="https://drive.example/folder",
            what_to_read="n",
            host="other",
            access_when_declared="not-checkable",
        ),
    )

    found = evidence_projects([radia], store, GROUPS)

    assert found.another_links == {
        ("radia-willow", "https://drive.example/folder"): ["C2"]
    }
    assert found.not_declared == {}
    assert [s.evidence_project for s in found.to_read] == ["radia-willow/lendly"]
    assert found.read_for[found.to_read[0].key] == ["C1", "C3"]
    named = summary(BatchResult(), found)
    assert "radia-willow, https://drive.example/folder for C2" in named


def test_without_the_store_only_the_roster_is_read() -> None:
    dorothy, radia = list(
        parse_roster(ROSTER, UPSTREAMS, names_evidence_projects=True)
    )[:2]

    found = evidence_projects([dorothy, radia], None, GROUPS)

    assert [(s.login, s.evidence_project) for s in found.to_read] == [
        ("dorothy-cedar", "dorothy-cedar/skywatch"),
        ("radia-willow", "radia-willow/lendly"),
    ]


def test_reading_nothing_a_student_who_declared_nothing_is_listed_not_declared() -> (
    None
):
    course = READS_NOTHING_FIXTURE
    iris, olive = course.roster(course.roster_csv)
    store = InMemoryStore()
    store.send_declaration(
        olive,
        FOR_EVERY_COMPETENCY,
        DeclarationPayload(
            url="https://github.com/olive/orchard",
            what_to_read="n",
            repository_path="olive/orchard",
            host="github",
            access_when_declared="readable",
        ),
    )

    found = evidence_projects([iris, olive], store, ORCHARD)

    assert found.not_declared == {iris.github_login: ["C1", "C2", "C3"]}
    assert [(s.login, s.evidence_project) for s in found.to_read] == [
        (olive.github_login, "olive/orchard")
    ]
    assert evidence_projects([iris], None, ORCHARD).not_declared == {
        iris.github_login: ["C1", "C2", "C3"]
    }
    assert (
        f"\n  {iris.github_login} for C1, C2, C3: not declared: no Evidence Project "
        "to read" in summary(BatchResult(), found)
    )


def _declared(repository: str) -> DeclarationPayload:
    return DeclarationPayload(
        url=f"https://github.com/{repository}",
        what_to_read="n",
        repository_path=Repository(repository),
        host="github",
        access_when_declared="readable",
    )


def test_each_distinct_project_of_a_student_is_read_once_for_the_competencies_using_it() -> (  # noqa: E501
    None
):
    dorothy, radia = list(
        parse_roster(ROSTER, UPSTREAMS, names_evidence_projects=True)
    )[:2]
    store = InMemoryStore()
    store.send_declaration(radia, FOR_EVERY_COMPETENCY, _declared("radia/notes"))
    store.send_declaration(radia, "C2", _declared("radia/api"))
    store.send_declaration(dorothy, "C3", _declared("dorothy-cedar/skywatch"))

    found = evidence_projects([dorothy, radia], store, GROUPS)

    assert [(s.login, s.evidence_project) for s in found.to_read] == [
        ("dorothy-cedar", "dorothy-cedar/skywatch"),
        ("radia-willow", "radia/notes"),
        ("radia-willow", "radia/api"),
    ]
    assert found.read_for == {
        ("dorothy-cedar", "dorothy-cedar/skywatch"): ["C1", "C2", "C3"],
        ("radia-willow", "radia/notes"): ["C1", "C3"],
        ("radia-willow", "radia/api"): ["C2"],
    }


def test_reading_nothing_a_competency_declared_for_no_other_is_listed_not_declared() -> (  # noqa: E501
    None
):
    course = READS_NOTHING_FIXTURE
    iris, olive = course.roster(course.roster_csv)
    store = InMemoryStore()
    store.send_declaration(olive, "C1", _declared("olive/orchard"))

    found = evidence_projects([iris, olive], store, ORCHARD)

    assert found.not_declared == {
        iris.github_login: ["C1", "C2", "C3"],
        olive.github_login: ["C2", "C3"],
    }
    assert found.read_for == {(olive.github_login, "olive/orchard"): ["C1"]}
    assert f"\n  {olive.github_login} for C2, C3: not declared" in summary(
        BatchResult(), found
    )


def test_the_batch_stores_each_student_and_repository_in_its_own_commit() -> None:
    data = WorkspaceDataInMemory()
    reader = RepositoryReader(
        recorded_github("empty-repository", "fallback-default", "deleted-pr-branch"),
        WorkspaceDataReadings(data),
        now=lambda: NOW,
    )

    result = read_all(roster_students(ROSTER), reader)

    assert result.failures == {}
    assert sorted(data.files) == [
        "repository-readings/barbara-willow/barbara-willow/lendly.json",
        "repository-readings/dorothy-cedar/dorothy-cedar/skywatch.json",
        "repository-readings/radia-willow/radia-willow/lendly.json",
    ]
    assert len(data.commits) == 3
    assert (
        json.loads(
            data.files["repository-readings/dorothy-cedar/dorothy-cedar/skywatch.json"]
        )["branches_read"]
        == 1
    )


def test_a_repository_that_cannot_be_read_is_named_and_the_others_are_stored() -> None:
    data = WorkspaceDataInMemory()
    github = recorded_github(
        "empty-repository", "fallback-default", "deleted-pr-branch"
    )
    github.set("repos/radia-willow/lendly", 404, {"message": "Not Found"})
    reader = RepositoryReader(github, WorkspaceDataReadings(data), now=lambda: NOW)

    result = read_all(roster_students(ROSTER), reader)

    assert list(result.failures) == ["radia-willow, radia-willow/lendly"]
    assert "repository-readings/barbara-willow/barbara-willow/lendly.json" in data.files


def test_the_app_reads_the_batch_file_without_asking_github() -> None:
    data = WorkspaceDataInMemory()
    read_all(
        roster_students(ROSTER),
        RepositoryReader(
            recorded_github(
                "empty-repository", "fallback-default", "deleted-pr-branch"
            ),
            WorkspaceDataReadings(data),
            now=lambda: NOW,
        ),
    )
    github = recorded_github()
    app_reader = RepositoryReader(github, WorkspaceDataReadings(data), now=lambda: NOW)

    reading = app_reader.read(REPOSITORIES["deleted-pr-branch"])

    assert github.requests == []
    assert reading.pull_requests_read == 4


def test_a_repository_missing_from_the_batch_is_read_on_first_view_and_stored() -> None:
    data = WorkspaceDataInMemory()
    github = recorded_github("work-off-default")
    app_reader = RepositoryReader(github, WorkspaceDataReadings(data), now=lambda: NOW)

    reading = app_reader.read(REPOSITORIES["work-off-default"])

    assert github.requests
    assert (
        "repository-readings/rosalind-willow/rosalind-willow/lendly.json" in data.files
    )
    assert not reading.empty


def test_writing_to_workspace_data_is_one_commit_retried_when_the_branch_moved() -> (
    None
):
    calls: list[str] = []
    heads = iter(["a" * 40, "b" * 40])
    moves = iter([422, 200])

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(f"{request.method} {request.url.path}")
        path = request.url.path
        if path.endswith("/git/ref/heads/workspace-data"):
            return httpx.Response(200, json={"object": {"sha": next(heads)}})
        if "/git/commits/" in path:
            return httpx.Response(200, json={"tree": {"sha": "t" * 40}})
        if path.endswith("/git/trees"):
            tree = json.loads(request.content)["tree"]
            assert [t["path"] for t in tree] == [
                "repository-readings/a.json",
                "repository-readings/b.json",
            ]
            return httpx.Response(201, json={"sha": "n" * 40})
        if path.endswith("/git/commits"):
            return httpx.Response(201, json={"sha": "c" * 40})
        if path.endswith("/git/refs/heads/workspace-data"):
            return httpx.Response(next(moves), json={})
        return httpx.Response(404)

    data = GitHubWorkspaceData(
        "demo-school/demo-course",
        lambda: "token",
        client=httpx.Client(
            base_url="https://api.github.com", transport=httpx.MockTransport(handle)
        ),
    )
    data.write(
        {"repository-readings/a.json": b"{}", "repository-readings/b.json": b"{}"},
        "data: batch",
    )

    assert (
        calls.count(
            "PATCH /repos/demo-school/demo-course/git/refs/heads/workspace-data"
        )
        == 2
    )
    assert calls.count("POST /repos/demo-school/demo-course/git/trees") == 2


def test_reading_a_file_from_workspace_data() -> None:
    content = base64.b64encode(b"github_login\r\n").decode()

    def handle(request: httpx.Request) -> httpx.Response:
        if (
            request.url.path.endswith("/contents/roster.csv")
            and request.url.params["ref"] == "workspace-data"
        ):
            return httpx.Response(200, json={"content": content, "sha": "s"})
        return httpx.Response(404)

    data = GitHubWorkspaceData(
        "demo-school/demo-course",
        lambda: "token",
        client=httpx.Client(
            base_url="https://api.github.com", transport=httpx.MockTransport(handle)
        ),
    )
    assert data.read("roster.csv") == b"github_login\r\n"
    assert data.read("repository-readings/nobody.json") is None


def test_the_batch_without_a_repository_refuses_before_asking_github(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("WORKSPACE_REPOSITORY", "")
    roster = tmp_path / "roster.csv"
    roster.write_text(ROSTER, encoding="utf-8")

    with pytest.raises(ConfigurationError, match=r"WORKSPACE_REPOSITORY\b"):
        main(["read-repositories", "--roster", str(roster)])
