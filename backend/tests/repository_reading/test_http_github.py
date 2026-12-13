import logging

import httpx
import pytest

from app.repository_reading.github import GitHubError, HttpGitHub, RateLimited
from app.roster import Repository

TOKENS = {"ada/bakery": "ada's"}


def token_for(repository: Repository) -> str:
    return TOKENS.get(repository.lower(), "default")


def client(handle: httpx.MockTransport) -> httpx.Client:
    return httpx.Client(base_url="https://api.github.com", transport=handle)


def test_every_page_of_a_list_uses_the_token_of_its_repository() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.headers["Authorization"] != "Bearer ada's":
            return httpx.Response(403, json={"message": "Not accessible"})
        if request.url.params.get("page") == "2":
            return httpx.Response(200, json=[{"name": "b"}])
        return httpx.Response(
            200,
            json=[{"name": "a"}],
            headers={
                "link": "<https://api.github.com/repositories/42/branches"
                '?per_page=100&page=2>; rel="next"'
            },
        )

    github = HttpGitHub(token_for, client(httpx.MockTransport(handle)))

    first = github.get("repos/ada/bakery/branches?per_page=100")
    assert first.next_page is not None
    second = github.get(first.next_page)

    assert (second.status, second.body) == (200, [{"name": "b"}])


class Waits:
    def __init__(self) -> None:
        self.seconds: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)


def answering(*responses: httpx.Response) -> tuple[HttpGitHub, Waits]:
    queue = list(responses)
    waits = Waits()

    def handle(request: httpx.Request) -> httpx.Response:
        return queue.pop(0)

    github = HttpGitHub(
        token_for,
        client(httpx.MockTransport(handle)),
        sleep=waits,
        now=lambda: 1_000.0,
    )
    return github, waits


LIMITED = {"message": "You have exceeded a secondary rate limit."}


def test_a_rate_limit_is_waited_out_once_then_read_again() -> None:
    github, waits = answering(
        httpx.Response(403, json=LIMITED, headers={"retry-after": "7"}),
        httpx.Response(200, json=[]),
    )

    assert github.get("repos/ada/bakery/branches").status == 200
    assert waits.seconds == [7]


def test_a_rate_limit_waits_until_the_reset_and_never_more_than_a_minute() -> None:
    github, waits = answering(
        httpx.Response(
            429,
            json=LIMITED,
            headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "5000"},
        ),
        httpx.Response(200, json=[]),
    )

    github.get("repos/ada/bakery/branches")
    assert waits.seconds == [60]


def test_an_instance_tries_no_server_error_again() -> None:
    github, waits = answering(httpx.Response(500), httpx.Response(200, json=[]))

    with pytest.raises(GitHubError):
        github.get("repos/ada/bakery/branches")

    assert waits.seconds == []


def test_a_rate_limit_that_holds_after_the_wait_is_raised_as_such(
    caplog: pytest.LogCaptureFixture,
) -> None:
    github, waits = answering(
        httpx.Response(403, json=LIMITED, headers={"retry-after": "1"}),
        httpx.Response(403, json=LIMITED, headers={"retry-after": "1"}),
    )

    with caplog.at_level(logging.WARNING), pytest.raises(RateLimited):
        github.get("repos/ada/bakery/branches")

    assert waits.seconds == [1]
    assert "retry-after=1" in caplog.text
    assert "secondary rate limit" in caplog.text
    assert "ada's" not in caplog.text


def test_a_refused_access_is_logged_and_returned_without_waiting(
    caplog: pytest.LogCaptureFixture,
) -> None:
    github, waits = answering(
        httpx.Response(
            403,
            json={"message": "Resource not accessible by integration"},
            headers={"x-ratelimit-remaining": "4999", "x-ratelimit-reset": "1700"},
        ),
    )

    with caplog.at_level(logging.WARNING):
        assert github.get("repos/ada/bakery/branches").status == 403

    assert waits.seconds == []
    assert "with 403" in caplog.text
    assert "x-ratelimit-remaining=4999" in caplog.text
    assert "x-ratelimit-reset=1700" in caplog.text
    assert "Resource not accessible by integration" in caplog.text


def test_a_rate_limit_with_an_unreadable_reset_waits_a_minute() -> None:
    github, waits = answering(
        httpx.Response(403, json=LIMITED, headers={"x-ratelimit-remaining": "0"}),
        httpx.Response(200, json=[]),
    )

    github.get("repos/ada/bakery/branches")
    assert waits.seconds == [60]


def test_a_refused_access_after_the_wait_is_returned_as_today() -> None:
    github, waits = answering(
        httpx.Response(403, json=LIMITED, headers={"retry-after": "1"}),
        httpx.Response(403, json={"message": "Resource not accessible"}),
    )

    assert github.get("repos/ada/bakery/branches").status == 403
    assert waits.seconds == [1]


def test_a_retry_after_given_as_a_date_waits_a_minute() -> None:
    github, waits = answering(
        httpx.Response(
            429,
            json=["not a refusal's body"],
            headers={"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"},
        ),
        httpx.Response(200, json=[]),
    )

    assert github.get("repos/ada/bakery/branches").status == 200
    assert waits.seconds == [60]
