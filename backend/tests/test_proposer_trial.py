from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

import pytest

from app.__main__ import main
from app.proposals import FakeProposer, Proposed, ToPropose
from app.proposals.trial import Rhythm, read_answers, try_the_provider
from app.settings import ConfigurationError, Settings

DEMO_ANSWERS = (
    Path(__file__).parent / "fixtures" / "proposer-trial" / "demo-answers.json"
)
RHYTHM = Rhythm(per_minute=4, interval=35, token_budget=60_000)


@dataclass
class FakeTime:
    now: float = 1_000.0
    calls: list[float] = field(default_factory=list)

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


@dataclass
class Timed:
    time: FakeTime
    proposer: FakeProposer

    def propose(self, batch: Sequence[ToPropose]) -> Proposed:
        self.time.calls.append(self.time.now)
        self.time.now += 3
        return self.proposer.propose(batch)


def test_the_trial_replays_batched_then_one_by_one_and_counts_agreement() -> None:
    answers = read_answers(DEMO_ANSWERS)
    time = FakeTime()
    proposer = Timed(time, FakeProposer(answers.levels))

    trial = try_the_provider(proposer, answers.items, RHYTHM, time, time.sleep)

    assert all(b - a >= RHYTHM.interval for a, b in pairwise(time.calls))
    assert len(trial.one_by_one.calls) == len(answers.items)
    assert len(trial.batched.calls) < len(trial.one_by_one.calls)
    assert trial.compared == trial.agreeing == len(answers.items)
    assert max(trial.batched.delays.values()) <= RHYTHM.interval + 3


def test_the_trial_without_the_ai_provider_settings_names_them(
    test_settings: Settings,
) -> None:
    with pytest.raises(ConfigurationError, match="WORKSPACE_AI_PROVIDER_URL"):
        main(["try-the-ai-provider", str(DEMO_ANSWERS)], test_settings)
