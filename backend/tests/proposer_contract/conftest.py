from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import Clock
from proposal_helpers import LEVELS

from app.proposals import (
    FakeProposer,
    Proposed,
    Proposer,
    ProviderFailed,
    ProviderProposer,
    ToPropose,
)

RECORDINGS = Path(__file__).parents[1] / "fixtures" / "proposer-recordings"
FICTIONAL_ADDRESS = "https://ai-provider.invalid/v1"
FICTIONAL_MODEL = "fictional-model"
FICTIONAL_KEY = "fictional-key-never-logged"


@dataclass(frozen=True)
class Script:
    failing_calls: int = 0
    dropping: tuple[str, ...] = ()
    quoting: str | None = None


@dataclass
class Scripted:
    script: Script
    proposer: FakeProposer = field(default_factory=lambda: FakeProposer(LEVELS))
    calls: int = 0

    def propose(self, batch: Sequence[ToPropose]) -> Proposed:
        self.calls += 1
        if self.calls <= self.script.failing_calls:
            raise ProviderFailed("The scripted call failed")
        proposed = self.proposer.propose(batch)
        dropped = {
            item.key
            for item in batch
            if self.calls == self.script.failing_calls + 1
            and item.answer in self.script.dropping
        }
        answers = [a for a in proposed.answers if a.key not in dropped]
        if self.script.quoting is not None:
            answers = [replace(a, quote=self.script.quoting) for a in answers]
        return Proposed(answers, proposed.summaries)


@dataclass
class Replay:
    exchanges: list[dict[str, Any]]
    requests: list[httpx.Request] = field(default_factory=list)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert self.exchanges, "a call the recording does not hold"
        exchange = self.exchanges.pop(0)
        sent = "\n".join(m["content"] for m in json.loads(request.content)["messages"])
        for text in exchange["request_holds"]:
            assert json.dumps(text, ensure_ascii=False)[1:-1] in sent, text
        self.requests.append(request)
        response = exchange["response"]
        return httpx.Response(response["status"], json=response.get("body"))


@dataclass
class Timed:
    proposer: Proposer
    clock: Clock
    calls: list[tuple[datetime, list[ToPropose]]] = field(default_factory=list)

    def propose(self, batch: Sequence[ToPropose]) -> Proposed:
        self.calls.append((self.clock(), list(batch)))
        return self.proposer.propose(batch)


@dataclass
class Side:
    name: str
    make: Callable[[str, Script], Proposer]
    replays: list[Replay] = field(default_factory=list)

    def proposer(self, clock: Clock, recording: str, script: Script) -> Timed:
        return Timed(self.make(recording, script), clock)

    @property
    def requests(self) -> list[httpx.Request]:
        return [request for replay in self.replays for request in replay.requests]


def fake_side() -> Side:
    return Side("fake", lambda recording, script: Scripted(script))


def provider_side() -> Side:
    replays: list[Replay] = []

    def replayed(recording: str, script: Script) -> ProviderProposer:
        exchanges = json.loads(
            (RECORDINGS / f"{recording}.json").read_text(encoding="utf-8")
        )["exchanges"]
        replays.append(Replay(exchanges))
        return provider_on(replays[-1])

    return Side("provider", replayed, replays)


def provider_on(replay: Replay) -> ProviderProposer:
    return ProviderProposer(
        FICTIONAL_ADDRESS,
        FICTIONAL_MODEL,
        FICTIONAL_KEY,
        LEVELS,
        httpx.Client(transport=httpx.MockTransport(replay)),
    )


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.fixture(params=["fake", "provider"])
def side(request: pytest.FixtureRequest) -> Side:
    return fake_side() if request.param == "fake" else provider_side()
