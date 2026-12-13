import httpx
import pytest
from conftest import MakeClient, sign_in
from courses_under_test import on_the_two_group_fixture
from fastapi.testclient import TestClient

from app.evidence_panel import FakeAccessCheck

from .roster_on_github import ADA, AFTER, BEFORE, RosterOnGitHub

pytestmark = on_the_two_group_fixture

LATER = "b" * 40
PANEL = "/api/competencies/C1/evidence-panel"


def signed_in(make_client: MakeClient, roster: RosterOnGitHub) -> TestClient:
    client = make_client(
        repository_reading=roster.the_instances_reader(),
        access_check=FakeAccessCheck(),
        clock=lambda: roster.clock.at,
    )
    sign_in(client, ADA.github_id)
    return client


def test_a_refresh_after_the_reading_day_stores_no_later_commit(
    make_client: MakeClient,
) -> None:
    roster = RosterOnGitHub(AFTER, [ADA])
    roster.read_repositories()
    read_by_the_instructor = roster.stored_heads()
    roster.commits(ADA, LATER)
    client = signed_in(make_client, roster)

    refreshed = client.post(f"{PANEL}/refresh")

    assert refreshed.status_code == 200
    assert refreshed.json()["unavailable"] is None
    assert roster.stored_heads() == read_by_the_instructor


def test_only_the_instructor_reads_a_repository_for_the_first_time_after_the_reading_day(  # noqa: E501
    make_client: MakeClient,
) -> None:
    roster = RosterOnGitHub(AFTER, [ADA])
    client = signed_in(make_client, roster)

    assert client.get(PANEL).json()["unavailable"]
    assert client.post(f"{PANEL}/refresh").json()["unavailable"]
    assert roster.stored_heads() == {}

    assert roster.read_repositories() == 0
    assert list(roster.stored_heads()) == [ADA.github_login]


def test_a_refresh_before_the_reading_day_still_reads_the_new_commits(
    make_client: MakeClient,
) -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    roster.read_repositories()
    roster.commits(ADA, LATER)

    signed_in(make_client, roster).post(f"{PANEL}/refresh")

    assert roster.stored_heads() == {ADA.github_login: LATER}


def test_an_instance_reads_with_its_own_installation_when_the_lookup_fails(
    make_client: MakeClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    roster = RosterOnGitHub(BEFORE, [ADA])
    roster.read_as_the_app(monkeypatch)
    client = signed_in(make_client, roster)
    roster.answers_first(ADA, httpx.Response(500))

    assert client.post(f"{PANEL}/refresh").json()["unavailable"] is None

    assert roster.clock.waits == []
    assert list(roster.stored_heads()) == [ADA.github_login]
