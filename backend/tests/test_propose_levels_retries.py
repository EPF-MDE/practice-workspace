from subprocess import CompletedProcess, TimeoutExpired

import httpx
import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import label
from machine_helpers import TOP, on_the_day
from propose_levels_helpers import (
    ADDRESS,
    NOT_SIGNED_IN,
    Command,
    a_command,
    not_signed_in,
    printed,
)

from app.settings import Settings

CUT = httpx.ConnectError("refused")


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def command(make_client: MakeClient, test_settings: Settings) -> Command:
    return a_command(make_client, test_settings, "First.")


def test_an_instance_that_does_not_answer_is_asked_again_after_longer_waits(
    command: Command, capsys: pytest.CaptureFixture[str]
) -> None:
    slow, broken = httpx.ReadTimeout("slow"), httpx.Response(503)
    command.network = [CUT, slow, broken, CUT, CUT, CUT, CUT, None, CUT]

    assert command.run(seconds=300) == 0

    assert command.waits[:8] == [5, 10, 20, 40, 60, 60, 60, 5]
    assert command.day.point("ada-willow", 1)["level"] == label(TOP)
    lines = capsys.readouterr().out.splitlines()
    errors = [line for line in lines if "trying again" in line][:8]
    for line, wait in zip(errors, command.waits[:8], strict=True):
        assert ADDRESS in line
        assert f"{wait} s" in line


def test_a_reply_survives_an_outage_longer_than_its_loan(command: Command) -> None:
    command.at[1] = lambda: command.network.extend(
        [CUT] * 4 + [httpx.Response(502)] * 3
    )

    command.run(seconds=300)

    assert len(command.calls) == 1
    assert command.day.point("ada-willow", 1)["level"] == label(TOP)


def test_a_call_to_claude_that_fails_is_made_again_on_the_same_batch(
    command: Command, capsys: pytest.CaptureFixture[str]
) -> None:
    command.claude = [
        not_signed_in(),
        CompletedProcess([], 7, b"", b""),
        FileNotFoundError("claude"),
        printed("Cut short", is_error=True, exit_code=1),
    ]

    command.run(seconds=100)

    assert len(command.lent) == 1
    assert [(call.at, call.timeout) for call in command.calls] == [
        (0, 150),
        (8, 142),
        (21, 129),
        (44, 106),
        (87, 63),
    ]
    assert command.day.point("ada-willow", 1)["level"] == label(TOP)
    _connected, signed_out, crashed, *_ = capsys.readouterr().out.splitlines()
    assert NOT_SIGNED_IN in signed_out
    assert "7" in crashed


@pytest.mark.parametrize(
    "claude",
    [[TimeoutExpired("claude", 150)], [not_signed_in()] * 5],
    ids=["no reply", "failing"],
)
def test_a_batch_claude_does_not_read_in_150_s_is_left_for_the_next_loan(
    command: Command, claude: list[Exception | CompletedProcess[bytes]]
) -> None:
    command.claude = claude

    command.run(seconds=240)

    last = command.calls[-1]
    assert len(command.lent) == 2
    assert all(call.at + call.timeout == 150 for call in command.calls[:-1])
    assert (last.at, last.timeout) == (180, 150)
    assert command.day.point("ada-willow", 1)["level"] == label(TOP)


def test_after_a_restart_of_the_instance_the_command_goes_on_with_its_next_batch(
    make_client: MakeClient, command: Command
) -> None:
    def restart() -> None:
        day = command.day
        command.day = on_the_day(make_client, command.settings, day.clock, day.store)

    command.at[1] = restart

    assert command.run(seconds=60) == 0

    assert len(command.lent) == 2
    assert command.day.point("ada-willow", 1)["level"] == label(TOP)


def test_a_refused_reply_is_dropped_and_the_command_goes_on(command: Command) -> None:
    command.network = [None, httpx.Response(413)]

    assert command.run(seconds=240) == 0

    assert [call.at for call in command.calls] == [0, 183]
    assert command.day.point("ada-willow", 1)["level"] == label(TOP)


def test_replies_that_keep_nothing_are_asked_for_again_after_longer_waits(
    command: Command,
) -> None:
    command.claude = [printed("No level.")] * 5

    command.run(seconds=300)

    assert command.waits[:6] == [5, 10, 20, 40, 60, 5]
    assert command.day.point("ada-willow", 1)["level"] == label(TOP)
