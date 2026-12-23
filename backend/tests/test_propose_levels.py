import json
import os
import re

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import label
from machine_helpers import KEY, TOP
from propose_levels_helpers import ADDRESS, Command, a_command

from app.settings import Settings

ALAN = 1041


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture
def command(make_client: MakeClient, test_settings: Settings) -> Command:
    return a_command(make_client, test_settings, "Première réponse.", "Second.")


def test_the_levels_reach_the_dashboard_and_an_answer_sent_later_is_read_too(
    command: Command, capsys: pytest.CaptureFixture[str]
) -> None:
    day = command.day
    command.at[60] = lambda: day.send(ALAN, "Third.")

    exit_code = command.run(seconds=90)

    assert exit_code == 0
    assert [day.point("ada-willow", n)["level"] for n in (1, 2)] == [label(TOP)] * 2
    assert day.point("alan-willow", 1)["level"] == label(TOP)
    connected, first, later, _stopped = capsys.readouterr().out.splitlines()
    assert ADDRESS in connected
    assert re.findall(r"\d+", first) == ["2", "3", "1302", "40", "2"]
    assert re.findall(r"\d+", later) == ["1", "3", "1302", "40", "1"]


def test_claude_gets_the_batch_alone_with_no_tool_and_no_key(
    command: Command, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-fictional-api-key")
    monkeypatch.setenv("WORKSPACE_PROPOSALS_KEY", KEY)
    monkeypatch.setenv("ANOTHER_VARIABLE", "stays")
    rest = dict(os.environ)
    del rest["ANTHROPIC_API_KEY"], rest["WORKSPACE_PROPOSALS_KEY"]

    command.run(seconds=10)

    [batch], [call] = command.lent, command.calls
    assert call.arguments == [
        "claude",
        "-p",
        "--safe-mode",
        "--tools",
        "",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--model",
        "claude-opus-5-6",
        "--output-format",
        "json",
        "--system-prompt",
        batch["instructions"],
    ]
    assert json.loads(call.input) == batch["document"]
    assert "Première réponse.".encode() in call.input
    assert call.env == rest
    assert call.files == []
    assert call.timeout == 150


def test_the_machine_is_kept_awake_while_the_command_runs(command: Command) -> None:
    command.run(seconds=30)

    assert command.started == [["caffeinate", "-i", "-w", str(os.getpid())]]


def test_a_machine_without_caffeinate_has_its_levels_too(command: Command) -> None:
    command.has_caffeinate = False

    assert command.run(seconds=30) == 0
    assert command.day.point("ada-willow", 1)["level"] == label(TOP)
