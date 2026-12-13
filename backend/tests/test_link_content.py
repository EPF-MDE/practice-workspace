import base64
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from app.link_content import HostedLinkReader, LinkContent
from app.repository_reading import HttpGitHub, static_token

GITHUB_API = "https://api.github.com"
GITLAB_API = "https://gitlab.com/api/v4"
LENDLY = "repos/ada-willow/lendly"
SKYWATCH = "projects/grace-cedar%2Fskywatch"
CHANGED = "2099-04-01T10:00:00Z"
CHANGED_AT = datetime(2099, 4, 1, 10, tzinfo=UTC)
README = "# Lendly\n\nLendly names the evidence of each loan."
KEPT_AT_MOST = 3_000 * 4 + 50

Answers = dict[str, tuple[int, Any]]


def encoded(text: str, path: str = "README.md") -> dict[str, str]:
    return {
        "type": "file",
        "path": path,
        "encoding": "base64",
        "content": base64.b64encode(text.encode()).decode(),
    }


def commits_on_github() -> list[dict[str, Any]]:
    return [{"commit": {"committer": {"date": CHANGED}}}]


def host(answers: Answers, seen: list[httpx.Request]) -> httpx.MockTransport:
    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        asked = request.url.raw_path.decode().lstrip("/").removeprefix("api/v4/")
        status, body = answers.get(asked, (404, {"message": "Not Found"}))
        if isinstance(body, str):
            return httpx.Response(status, text=body)
        return httpx.Response(status, json=body)

    return httpx.MockTransport(answer)


def reader(
    github: Answers | None = None, gitlab: Answers | None = None
) -> tuple[HostedLinkReader, list[httpx.Request]]:
    seen: list[httpx.Request] = []
    on_github = httpx.Client(base_url=GITHUB_API, transport=host(github or {}, seen))
    on_gitlab = httpx.Client(base_url=GITLAB_API, transport=host(gitlab or {}, seen))
    return (
        HostedLinkReader(
            lambda: HttpGitHub(static_token("fictional-token"), client=on_github),
            on_gitlab,
        ),
        seen,
    )


def test_a_github_file_is_read_with_its_last_change() -> None:
    links, _ = reader(
        {
            f"{LENDLY}/contents/docs/loans.md?ref=main": (
                200,
                encoded(README, "docs/loans.md"),
            ),
            f"{LENDLY}/commits?path=docs/loans.md&per_page=1&sha=main": (
                200,
                commits_on_github(),
            ),
        }
    )

    read = links.read("https://github.com/ada-willow/lendly/blob/main/docs/loans.md")

    assert read == LinkContent(README, CHANGED_AT)


def test_a_github_pull_request_is_read_with_its_changes_and_its_heads_date() -> None:
    links, _ = reader(
        {
            f"{LENDLY}/pulls/7": (
                200,
                {
                    "title": "Count loans",
                    "body": "Adds a test.",
                    "head": {"sha": "f00"},
                },
            ),
            f"{LENDLY}/pulls/7/files?per_page=100": (
                200,
                [{"filename": "test_loans.py", "patch": "+def test_count(): ..."}],
            ),
            f"{LENDLY}/commits/f00": (200, commits_on_github()[0]),
        }
    )

    read = links.read("https://github.com/ada-willow/lendly/pull/7/files")

    assert read is not None
    assert read.changed_at == CHANGED_AT
    for shown in ("Count loans", "Adds a test.", "test_loans.py", "def test_count"):
        assert shown in read.text


@pytest.mark.parametrize(
    ("link", "asked"),
    [
        ("https://github.com/ada-willow/lendly", f"{LENDLY}/readme"),
        (
            "https://github.com/ada-willow/lendly/tree/main/docs",
            f"{LENDLY}/readme/docs?ref=main",
        ),
    ],
)
def test_a_github_directorys_readme_is_read(link: str, asked: str) -> None:
    links, _ = reader({asked: (200, encoded(README))})

    read = links.read(link)

    assert read == LinkContent(README, None)


def test_what_is_read_is_cut_to_about_three_thousand_tokens() -> None:
    long = "Lendly keeps loans. " * 5_000
    links, _ = reader({f"{LENDLY}/readme": (200, encoded(long))})

    read = links.read("https://github.com/ada-willow/lendly")

    assert read is not None
    assert read.text.startswith(long[:1_000])
    assert len(read.text) <= KEPT_AT_MOST


@pytest.mark.parametrize(
    ("link", "answers", "shown"),
    [
        (
            "https://gitlab.com/grace-cedar/skywatch/-/blob/main/docs/sky.md",
            {
                f"{SKYWATCH}/repository/files/docs%2Fsky.md/raw?ref=main": (
                    200,
                    "Skywatch doubles its readers.",
                ),
                f"{SKYWATCH}/repository/commits?ref_name=main&path=docs%2Fsky.md"
                "&per_page=1": (200, [{"committed_date": CHANGED}]),
            },
            ["Skywatch doubles its readers."],
        ),
        (
            "https://gitlab.com/grace-cedar/skywatch/-/merge_requests/3",
            {
                f"{SKYWATCH}/merge_requests/3": (
                    200,
                    {"title": "Cache readers", "description": None, "sha": "b0a"},
                ),
                f"{SKYWATCH}/merge_requests/3/diffs?per_page=100": (
                    200,
                    [{"new_path": "cache.py", "diff": "+readers = {}"}],
                ),
                f"{SKYWATCH}/repository/commits/b0a": (
                    200,
                    {"committed_date": CHANGED},
                ),
            },
            ["Cache readers", "cache.py", "+readers = {}"],
        ),
        (
            "https://gitlab.com/grace-cedar/skywatch/-/tree/main/docs",
            {
                f"{SKYWATCH}/repository/tree?ref=main&path=docs": (
                    200,
                    [
                        {"name": "sky.md", "path": "docs/sky.md", "type": "blob"},
                        {"name": "README.md", "path": "docs/README.md", "type": "blob"},
                    ],
                ),
                f"{SKYWATCH}/repository/files/docs%2FREADME.md/raw?ref=main": (
                    200,
                    "The docs of Skywatch.",
                ),
                f"{SKYWATCH}/repository/commits?ref_name=main&path=docs%2FREADME.md"
                "&per_page=1": (200, [{"committed_date": CHANGED}]),
            },
            ["The docs of Skywatch."],
        ),
    ],
    ids=["file", "merge-request", "directory"],
)
def test_a_public_gitlab_project_is_read_without_credentials(
    link: str, answers: Answers, shown: list[str]
) -> None:
    links, seen = reader(gitlab=answers)

    read = links.read(link)

    assert read is not None
    assert read.changed_at == CHANGED_AT
    assert all(text in read.text for text in shown)
    assert seen
    assert all("authorization" not in request.headers for request in seen)


def test_a_github_link_is_not_read_when_the_instance_has_no_reading_app() -> None:
    links = HostedLinkReader(None, httpx.Client(transport=host({}, [])))

    assert links.read("https://github.com/ada-willow/lendly") is None


@pytest.mark.parametrize(
    "link",
    [
        "https://drive.example/folder",
        "https://github.com.drive.example/ada-willow/lendly",
        "https://drive.example/github.com/ada-willow/lendly",
        "http://github.com/ada-willow/lendly",
        "https://ada@github.com/ada-willow/lendly",
        "https://github.com:8443/ada-willow/lendly",
        "https://gist.github.com/ada-willow/f00",
        "https://raw.githubusercontent.com/ada-willow/lendly/main/README.md",
        "https://github.com/ada-willow/lendly/blob/main/../../../user",
        "https://github.com/ada-willow/lendly/issues/1",
        "https://gitlab.com/grace-cedar",
    ],
)
def test_a_link_outside_what_the_instance_reads_is_never_opened(
    link: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    requested = sent_anywhere(monkeypatch, lambda request: httpx.Response(404))

    assert real_reader().read(link) is None
    assert requested == []


@pytest.mark.parametrize(
    "link",
    [
        "https://github.com/ada-willow/lendly",
        "https://gitlab.com/grace-cedar/skywatch/-/blob/main/README.md",
    ],
)
def test_a_redirect_is_never_followed(
    link: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    requested = sent_anywhere(
        monkeypatch,
        lambda request: httpx.Response(
            302, headers={"location": "https://drive.example/elsewhere"}
        ),
    )

    assert real_reader().read(link) is None
    assert requested
    assert {request.url.host for request in requested} <= {
        "api.github.com",
        "gitlab.com",
    }


def real_reader() -> HostedLinkReader:
    return HostedLinkReader(lambda: HttpGitHub(static_token("fictional-token")))


def sent_anywhere(
    monkeypatch: pytest.MonkeyPatch,
    answer: Callable[[httpx.Request], httpx.Response],
) -> list[httpx.Request]:
    requested: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return answer(request)

    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda _, request: record(request)
    )
    return requested
