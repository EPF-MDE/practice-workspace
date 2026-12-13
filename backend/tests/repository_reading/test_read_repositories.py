import httpx

from .roster_on_github import ADA, BEFORE, RosterOnGitHub


def test_a_server_error_is_tried_again_and_the_repository_is_stored() -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    roster.answers_first(ADA, httpx.Response(500))

    assert roster.read_repositories() == 0

    assert roster.clock.waits == [2]
    assert list(roster.stored_heads()) == [ADA.github_login]
