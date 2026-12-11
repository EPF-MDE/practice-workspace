import httpx

from app.repository_reading.github import HttpGitHub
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
