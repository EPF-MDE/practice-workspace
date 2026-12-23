import logging
import re
from typing import Any, cast

import pytest
from conftest import MakeClient, sign_in
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import ADA, INSTRUCTOR, Clock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from machine_helpers import BATCHES, KEY, keyed, on_the_day

from app.settings import Settings

A_REPLY = f"{BATCHES}/a-batch/reply"
NOT_TEXT = b"\xff\xfe"
ONE_OF_EACH = {"group": "Willow", "change": "open", "github_id": str(ADA)}


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def both(client: TestClient, authorization: str | bytes | None) -> list[int]:
    headers: Any = {} if authorization is None else {"Authorization": authorization}
    return [
        client.post(route, content=NOT_TEXT, headers=headers).status_code
        for route in (BATCHES, A_REPLY)
    ]


@pytest.mark.parametrize(
    "closed", [{"proposals_key": ""}, {"proposer": "fake"}, {"proposer": "off"}]
)
def test_with_no_key_set_or_another_proposer_the_two_routes_do_not_exist(
    make_client: MakeClient, test_settings: Settings, closed: dict[str, str]
) -> None:
    client = make_client(settings=keyed(test_settings, **closed))

    for authorization in (f"Bearer {KEY}", "Bearer ", None):
        assert both(client, authorization) == [404, 404]


@pytest.mark.parametrize(
    "authorization",
    [
        None,
        "",
        KEY,
        "Bearer",
        "Bearer ",
        "Bearer another-key",
        f"Bearer {KEY}x",
        f"Bearer {KEY[:-1]}",
        f"Basic {KEY}",
        "Bearer clé".encode(),
        b"Bearer \xff",
    ],
)
def test_a_key_missing_or_wrong_is_refused_whatever_it_is_sent_with(
    make_client: MakeClient,
    test_settings: Settings,
    authorization: str | bytes | None,
) -> None:
    client = make_client(settings=keyed(test_settings))

    assert both(client, authorization) == [401, 401]


@pytest.mark.parametrize("key", [KEY, "clé"])
def test_the_key_opens_the_two_routes(
    make_client: MakeClient, test_settings: Settings, key: str
) -> None:
    client = make_client(settings=keyed(test_settings, proposals_key=key))

    assert both(client, f"Bearer {key}".encode()) == [204, 410]


def test_with_the_key_set_the_ai_provider_is_not_the_one_to_propose(
    make_client: MakeClient, test_settings: Settings
) -> None:
    provider = {f"ai_provider_{name}": "fictional" for name in ("url", "model", "key")}
    client = make_client(settings=keyed(test_settings, **provider))

    assert both(client, f"Bearer {KEY}") == [204, 410]


def test_the_key_opens_no_other_route(
    make_client: MakeClient, test_settings: Settings
) -> None:
    client = make_client(settings=keyed(test_settings, instructor_github_id=INSTRUCTOR))
    routes = [
        (method, re.sub(r"{(\w+)}", lambda p: ONE_OF_EACH.get(p[1], "C1"), path))
        for path, methods in cast(FastAPI, client.app).openapi()["paths"].items()
        for method in methods
    ]
    instructors = [r for r in routes if r[1].startswith("/api/instructor")]
    assert len(instructors) > 5

    for method, path in routes:
        without = client.request(method, path)
        with_it = client.request(
            method, path, headers={"Authorization": f"Bearer {KEY}"}
        )
        assert (with_it.status_code, with_it.text) == (
            without.status_code,
            without.text,
        ), path
        if (method, path) in instructors:
            assert with_it.status_code == 401, path


@pytest.mark.parametrize("signed_in", [INSTRUCTOR, ADA])
def test_a_browser_session_does_not_open_the_two_routes(
    make_client: MakeClient, test_settings: Settings, signed_in: int
) -> None:
    client = make_client(settings=keyed(test_settings, instructor_github_id=INSTRUCTOR))
    sign_in(client, signed_in)

    assert both(client, None) == [401, 401]


def test_the_two_routes_are_left_out_of_the_api_schema(
    make_client: MakeClient, test_settings: Settings
) -> None:
    client = make_client(settings=keyed(test_settings))

    paths = cast(FastAPI, client.app).openapi()["paths"]

    assert paths and not any(path.startswith(BATCHES) for path in paths)


def test_the_key_is_in_no_log_and_no_response(
    make_client: MakeClient, test_settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    day = on_the_day(make_client, keyed(test_settings), Clock())
    day.send(ADA, "My answer.")
    client = TestClient(day.eval_.instructor.app)
    batch = day.machine.ask()

    responses = [
        batch,
        day.machine.hand_back(batch.json()["id"], "not a reply"),
        day.machine.hand_back("another", "not a reply"),
        client.post(BATCHES, headers={"Authorization": f"Bearer {KEY}x"}),
        client.post(BATCHES, headers={"Authorization": KEY}),
    ]

    assert [r.status_code for r in responses] == [200, 200, 410, 401, 401]
    assert not any(KEY in r.text or KEY in str(r.headers) for r in responses)
    assert KEY not in caplog.text
