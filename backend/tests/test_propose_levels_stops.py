from subprocess import CompletedProcess, TimeoutExpired

import httpx
import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import label
from machine_helpers import KEY, TOP, keyed
from propose_levels_helpers import ADDRESS, Command, a_command, printed

from app.settings import Settings

NEVER_PRINTED = "Something only a Student or Claude wrote."
A_PAGE = "<!doctype html><title>Another site</title>"


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def command(make_client: MakeClient, test_settings: Settings) -> Command:
    return a_command(make_client, test_settings, NEVER_PRINTED)


def test_a_wrong_key_stops_the_command_at_once(
    command: Command, test_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    command.settings = keyed(test_settings, proposals_key="another-key")

    assert command.run(seconds=60) == 1

    assert command.seconds == 0
    assert "WORKSPACE_PROPOSALS_KEY" in capsys.readouterr().out


def test_a_key_refused_later_stops_the_command_too(command: Command) -> None:
    command.network = [None, httpx.Response(401)]

    assert command.run(seconds=60) == 1


@pytest.mark.parametrize(
    "first",
    [
        httpx.Response(200, html=A_PAGE),
        httpx.Response(404, json={"detail": "Not Found"}),
        httpx.Response(307, headers={"Location": "https://another.example"}),
    ],
    ids=["a page", "not found", "a redirect"],
)
def test_a_first_answer_that_is_not_the_instances_stops_the_command(
    command: Command, first: httpx.Response, capsys: pytest.CaptureFixture[str]
) -> None:
    command.network = [httpx.Response(503), first]

    assert command.run(seconds=60) == 1

    assert command.waits == [5]
    message = capsys.readouterr().out.splitlines()[-1]
    assert ADDRESS in message
    assert "WORKSPACE_PROPOSALS_KEY" in message


@pytest.mark.parametrize("address", ["eval.example", "localhost:8000", "http://a:b"])
def test_an_address_that_is_not_one_stops_the_command(
    command: Command, address: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert command.run(seconds=60, address=address, http=httpx.Client()) == 1

    assert address in capsys.readouterr().out


def test_once_the_instance_has_answered_another_answer_is_not_the_end(
    command: Command,
) -> None:
    page, not_found = httpx.Response(200, html=A_PAGE), httpx.Response(404)
    command.network = [None, page, None, not_found]

    assert command.run(seconds=60) == 0

    assert command.waits[:3] == [5, 5, 5]
    assert command.day.point("ada-willow", 1)["level"] == label(TOP)


@pytest.mark.parametrize(
    ("network", "claude"),
    [
        ([], []),
        ([], [printed(NEVER_PRINTED)]),
        ([], [printed(NEVER_PRINTED, is_error=True, exit_code=1)]),
        ([], [printed(NEVER_PRINTED, exit_code=1, output_tokens=0)]),
        ([], [CompletedProcess([], 1, NEVER_PRINTED.encode(), NEVER_PRINTED.encode())]),
        ([], [TimeoutExpired("claude", 150, NEVER_PRINTED, NEVER_PRINTED)]),
        ([httpx.Response(200, json={"id": NEVER_PRINTED})], []),
        ([httpx.LocalProtocolError(f"Illegal header value 'Bearer {KEY}'")], []),
        ([None, httpx.Response(200, text=NEVER_PRINTED)], []),
        ([None, httpx.Response(401, text=NEVER_PRINTED)], []),
        ([None, httpx.Response(410, text=NEVER_PRINTED)], []),
        ([None, httpx.Response(413, text=NEVER_PRINTED)], []),
        ([None, httpx.Response(503, text=NEVER_PRINTED)], []),
    ],
)
def test_no_answer_no_reply_and_no_key_is_ever_printed(
    command: Command,
    network: list[Exception | httpx.Response | None],
    claude: list[Exception | CompletedProcess[bytes]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    command.network, command.claude = network, claude

    command.run(seconds=200)

    out, err = capsys.readouterr()
    assert out
    assert NEVER_PRINTED not in out + err
    assert KEY not in out + err
