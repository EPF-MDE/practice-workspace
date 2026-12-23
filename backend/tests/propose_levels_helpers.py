import json
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from subprocess import CompletedProcess, TimeoutExpired
from typing import Any

import httpx
from conftest import MakeClient
from eval_path_helpers import ADA, Clock
from fastapi.testclient import TestClient
from machine_helpers import BATCHES, OnTheDay, a_reply, keyed, on_the_day

from app.__main__ import main
from app.proposals.propose_levels import Outside
from app.settings import Settings

ADDRESS = "https://eval.example"
CLAUDE_TAKES = 3
NOT_SIGNED_IN = "Not logged in · Please run /login"


def printed(
    result: str, is_error: bool = False, exit_code: int = 0, output_tokens: int = 40
) -> CompletedProcess[bytes]:
    usage = {
        "input_tokens": 2,
        "cache_creation_input_tokens": 1000,
        "cache_read_input_tokens": 300,
        "output_tokens": output_tokens,
    }
    reply = {"type": "result", "is_error": is_error, "result": result, "usage": usage}
    return CompletedProcess([], exit_code, json.dumps(reply).encode(), b"")


def not_signed_in() -> CompletedProcess[bytes]:
    return printed(NOT_SIGNED_IN, is_error=True, exit_code=1, output_tokens=0)


@dataclass(frozen=True)
class Call:
    at: int
    arguments: list[str]
    input: bytes
    env: dict[str, str]
    timeout: float
    files: list[str]


@dataclass
class Command:
    day: OnTheDay
    settings: Settings
    network: list[Exception | httpx.Response | None] = field(default_factory=list)
    claude: list[Exception | CompletedProcess[bytes]] = field(default_factory=list)
    at: dict[int, Callable[[], object]] = field(default_factory=dict)
    has_caffeinate: bool = True
    seconds: int = 0
    stops_at: int = 0
    lent: list[dict[str, Any]] = field(default_factory=list)
    calls: list[Call] = field(default_factory=list)
    waits: list[float] = field(default_factory=list)
    started: list[list[str]] = field(default_factory=list)

    def run(
        self, seconds: int, address: str = ADDRESS, http: httpx.Client | None = None
    ) -> int:
        self.stops_at = seconds
        outside = Outside(
            http=http or httpx.Client(transport=httpx.MockTransport(self._answer)),
            run=self._run_claude,
            start=self._start,
            sleep=self._sleep,
            now=lambda: self.seconds,
        )
        return main(["propose-levels", address], self.settings, outside=outside)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        instead = self.network.pop(0) if self.network else None
        if isinstance(instead, Exception):
            raise instead
        if instead is not None:
            return instead
        answer = TestClient(self.day.eval_.instructor.app).request(
            request.method,
            str(request.url),
            content=request.content,
            headers=request.headers,
        )
        if request.url.path == BATCHES and answer.status_code == 200:
            self.lent.append(answer.json())
        return httpx.Response(answer.status_code, content=answer.content)

    def _run_claude(
        self,
        arguments: list[str],
        *,
        input: bytes,
        capture_output: bool,
        cwd: str,
        env: dict[str, str],
        timeout: float,
    ) -> CompletedProcess[bytes]:
        assert capture_output
        files = os.listdir(cwd)
        self.calls.append(Call(self.seconds, arguments, input, env, timeout, files))
        instead = self.claude.pop(0) if self.claude else None
        abandoned = isinstance(instead, TimeoutExpired)
        self._pass(timeout if abandoned else CLAUDE_TAKES)
        if isinstance(instead, Exception):
            raise instead
        return instead or printed(a_reply(json.loads(input)))

    def _start(self, arguments: list[str]) -> None:
        if not self.has_caffeinate:
            raise FileNotFoundError(arguments[0])
        self.started.append(arguments)

    def _sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self._pass(seconds)

    def _pass(self, seconds: float) -> None:
        for _ in range(int(seconds)):
            self.seconds += 1
            self.day.pass_time(1)
            self.at.pop(self.seconds, lambda: None)()
            if self.seconds == self.stops_at:
                raise KeyboardInterrupt


def a_command(make_client: MakeClient, settings: Settings, *answers: str) -> Command:
    day = on_the_day(make_client, keyed(settings), Clock())
    day.send(ADA, *answers)
    return Command(day, keyed(settings))
