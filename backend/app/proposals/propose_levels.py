from __future__ import annotations

import argparse
import contextlib
import json
import math
import os
import shlex
import subprocess
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx
from pydantic import BaseModel, TypeAdapter, ValidationError

from app.settings import Settings

from ._internal.routes import ReplyOut
from ._internal.scheduler import Batch

NAME = "propose-levels"
HELP = "have Claude Code propose a level for each Eval answer, during the Eval"
USAGE = """Takes the Eval answers from the Instance as the Students send them, has
Claude Code read them on this machine, and hands back the level it proposes for
each. The Dashboard shows them.

    cd backend
    uv run python -m app propose-levels https://ADDRESS-OF-THE-INSTANCE

It needs Claude Code installed and signed in (`claude`, then `/login`), and
WORKSPACE_PROPOSALS_KEY, in the environment or this repository's `.env`, with the
same value as on the Instance.

Start it before the first Group session and leave it running: it keeps the Mac
awake, and tries again by itself when the network or Claude fails. Ctrl-C stops
it, and no answer is lost: the Instance lends again what was being read, 3
minutes after it lent it.
"""

SECONDS_BEFORE_ASKING_AGAIN = 5
SECONDS_TO_READ_A_BATCH = 150
FIRST_WAIT, LONGEST_WAIT = 5, 60
CLAUDE = shlex.split(
    'claude -p --safe-mode --tools "" --strict-mcp-config --no-session-persistence'
    " --model claude-opus-5-6 --output-format json --system-prompt"
)
HIDDEN_FROM_CLAUDE = {"ANTHROPIC_API_KEY", "WORKSPACE_PROPOSALS_KEY"}


@dataclass(frozen=True)
class Outside:
    http: httpx.Client = field(default_factory=lambda: httpx.Client(timeout=30))
    run: Callable[..., subprocess.CompletedProcess[bytes]] = subprocess.run
    start: Callable[[list[str]], object] = subprocess.Popen
    sleep: Callable[[float], None] = time.sleep
    now: Callable[[], float] = time.monotonic


class _TryAgain(Exception):
    pass


class _DropTheBatch(Exception):
    pass


class _Stop(Exception):
    pass


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("address", help="the Instance's address, with https://")


def propose_levels(
    arguments: argparse.Namespace, settings: Settings, outside: Outside | None = None
) -> int:
    settings.require("Proposing the Eval's levels", "proposals_key")
    outside = outside or Outside()
    instance = _Instance(outside.http, arguments.address, settings.proposals_key)
    with contextlib.suppress(FileNotFoundError):
        outside.start(["caffeinate", "-i", "-w", str(os.getpid())])
    wait = FIRST_WAIT
    try:
        while True:
            batch = _until_it_works(instance.next_batch, outside)
            if batch is None:
                outside.sleep(SECONDS_BEFORE_ASKING_AGAIN)
                continue
            try:
                if _propose(batch, instance, outside):
                    wait = FIRST_WAIT
                else:
                    _say(f"Asking for the next batch in {wait} s")
                    outside.sleep(wait)
                    wait = _longer(wait)
            except _DropTheBatch as reason:
                _say(f"{reason}; batch dropped, asking for the next")
    except _Stop as reason:
        _say(str(reason))
        return 1
    except KeyboardInterrupt:
        _say("Stopped")
        return 0


def _propose(batch: Batch, instance: _Instance, outside: Outside) -> int:
    taken_at = outside.now()
    read_by = taken_at + SECONDS_TO_READ_A_BATCH
    reply = _until_it_works(
        lambda: _ask_claude(batch, read_by - outside.now(), outside), outside, read_by
    )
    kept = _until_it_works(lambda: instance.hand_back(batch, reply.result), outside)
    _say(
        f"Answers read: {len(batch.document['answers'])}"
        f" in {outside.now() - taken_at:.0f} s;"
        f" tokens: {reply.usage.tokens_in} in, {reply.usage.output_tokens} out;"
        f" Proposals kept: {kept}"
    )
    return kept


def _until_it_works[T](
    attempt: Callable[[], T], outside: Outside, give_up_at: float = math.inf
) -> T:
    wait = FIRST_WAIT
    while True:
        try:
            return attempt()
        except _TryAgain as failure:
            if outside.now() + wait >= give_up_at:
                raise _DropTheBatch(str(failure)) from None
            _say(f"{failure}; trying again in {wait} s")
        outside.sleep(wait)
        wait = _longer(wait)


def _longer(wait: int) -> int:
    return min(2 * wait, LONGEST_WAIT)


class _Instance:
    def __init__(self, http: httpx.Client, address: str, key: str):
        self._http = http
        self._address = address
        self._batches = f"{address.rstrip('/')}/api/proposals/batches"
        self._headers = {b"Authorization": f"Bearer {key}".encode()}
        self._has_answered = False

    def next_batch(self) -> Batch | None:
        answer = self._post(self._batches)
        batch = None if answer.status_code == 204 else self._read(answer, Batch)
        if not self._has_answered:
            _say(f"Connected to {self._address}: its answers are read as they come")
            self._has_answered = True
        return batch

    def hand_back(self, batch: Batch, reply: str) -> int:
        answer = self._post(f"{self._batches}/{batch.id}/reply", reply)
        if answer.status_code == 410:
            raise _DropTheBatch("The Instance no longer knows this batch")
        if answer.is_client_error:
            raise _DropTheBatch(
                f"The Instance refused the reply ({answer.status_code})"
            )
        return self._read(answer, ReplyOut).kept

    def _post(self, url: str, content: str = "") -> httpx.Response:
        try:
            answer = self._http.post(url, content=content, headers=self._headers)
        except (httpx.InvalidURL, httpx.UnsupportedProtocol):
            raise _Stop(
                f"{self._address} is not a web address: write it with its https://"
            ) from None
        except httpx.RequestError as error:
            raise _TryAgain(
                f"No answer from {self._address} ({type(error).__name__})"
            ) from None
        if answer.status_code == 401:
            raise _Stop(
                "The Instance refused the key: WORKSPACE_PROPOSALS_KEY must have"
                " the same value here and on the Instance"
            )
        if answer.is_server_error:
            raise _TryAgain(f"{self._address} answered {answer.status_code}")
        return answer

    def _read[T](self, answer: httpx.Response, shape: type[T]) -> T:
        try:
            return TypeAdapter(shape).validate_json(answer.content)
        except ValidationError:
            found = (
                f"{self._address} answered {answer.status_code},"
                " not what an Instance answers"
            )
            if self._has_answered:
                raise _TryAgain(found) from None
            raise _Stop(
                f"{found}: check the address, and that WORKSPACE_PROPOSALS_KEY"
                " is set on the Instance"
            ) from None


class _Usage(BaseModel):
    input_tokens: int
    cache_creation_input_tokens: int
    cache_read_input_tokens: int
    output_tokens: int

    @property
    def tokens_in(self) -> int:
        return (
            self.input_tokens
            + self.cache_creation_input_tokens
            + self.cache_read_input_tokens
        )


class _ClaudeReply(BaseModel):
    is_error: bool
    result: str
    usage: _Usage


def _ask_claude(batch: Batch, seconds: float, outside: Outside) -> _ClaudeReply:
    with tempfile.TemporaryDirectory() as empty_folder:
        try:
            done = outside.run(
                [*CLAUDE, batch.instructions],
                input=json.dumps(batch.document, ensure_ascii=False).encode(),
                capture_output=True,
                cwd=empty_folder,
                env={
                    k: v for k, v in os.environ.items() if k not in HIDDEN_FROM_CLAUDE
                },
                timeout=seconds,
            )
        except subprocess.TimeoutExpired:
            raise _TryAgain("Claude Code gave no reply in time") from None
        except OSError as error:
            raise _TryAgain(
                f"`claude` did not start ({type(error).__name__}): is it installed?"
            ) from None
    failed = _TryAgain(f"Claude Code failed with exit code {done.returncode}")
    try:
        reply = _ClaudeReply.model_validate_json(done.stdout)
    except ValidationError:
        raise failed from None
    if reply.is_error and reply.usage.output_tokens == 0:
        raise _TryAgain(f"Claude Code says: {reply.result}")
    if reply.is_error or done.returncode != 0:
        raise failed
    return reply


def _say(line: str) -> None:
    print(line, flush=True)
