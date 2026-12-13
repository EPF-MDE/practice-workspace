from __future__ import annotations

import argparse
import statistics
import time
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from app.settings import Settings
from app.store import DefocusPayload, EvalQuestionPayload

from ._internal.proposer import AnswerKey, ProposedAnswer, Proposer, ToPropose
from ._internal.provider import PROVIDER_SETTINGS, ProviderFailed, ProviderProposer

NAME = "try-the-ai-provider"
HELP = "replay fictional Eval answers against the AI provider, batched and one by one"
USAGE = """Replays fictional Eval answers against the AI provider of the Instance
settings at the rhythm of a common question's peak: first in batches, one call
every minimum interval up to the token budget per call, as the Instance does;
then one answer per call. It prints how long each answer waited for its
proposal, and how often the two runs agree. Run it before a Course's first
Eval, and set the interval and the token budget from what it shows.

    cd backend
    uv run python -m app try-the-ai-provider ANSWERS.json
    # the Demo's fictional answers
    uv run python -m app try-the-ai-provider \\
        tests/fixtures/proposer-trial/demo-answers.json --per-minute 4

ANSWERS.json holds {"levels": [...], "answers": [...]}, each answer with its
"student" (a label, never a name), its "question" as in a question set, its
"answer", and optionally "asked", "link", "link_content", "first_answer",
"follow_up" and "defocus". Use fictional answers only.
"""
PEAK_ANSWERS_PER_MINUTE = 4.0
CALLS_PER_ANSWER_AT_MOST = 4

Clock = Callable[[], float]
Sleep = Callable[[float], None]


class _TrialAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student: str
    question: EvalQuestionPayload
    answer: str = ""
    asked: str | None = None
    dont_know: bool = False
    link: str | None = None
    link_content: str | None = None
    first_answer: str | None = None
    follow_up: bool = False
    defocus: list[DefocusPayload] = Field(default_factory=list)


class _TrialFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    levels: list[str] = Field(min_length=2)
    answers: list[_TrialAnswer] = Field(min_length=1)


@dataclass(frozen=True)
class Answers:
    levels: tuple[str, ...]
    items: tuple[ToPropose, ...]


def read_answers(path: Path) -> Answers:
    found = _TrialFile.model_validate_json(path.read_text(encoding="utf-8"))
    students: dict[str, int] = {}
    items = []
    for answer in found.answers:
        fictional_id = students.setdefault(answer.student, len(students) + 1)
        items.append(
            ToPropose(
                key=AnswerKey(
                    fictional_id, 1, answer.question.number, answer.follow_up
                ),
                question=answer.question,
                asked=answer.asked or answer.question.wording,
                answer=answer.answer,
                dont_know=answer.dont_know,
                link=answer.link,
                link_content=answer.link_content,
                defocus=tuple(answer.defocus),
                first_answer=answer.first_answer,
            )
        )
    return Answers(tuple(found.levels), tuple(items))


@dataclass
class Run:
    delays: dict[AnswerKey, float] = field(default_factory=dict)
    read: dict[AnswerKey, str] = field(default_factory=dict)
    calls: list[float] = field(default_factory=list)
    failed_calls: int = 0

    def unproposed(self, answers: Sequence[ToPropose]) -> int:
        return sum(1 for item in answers if item.key not in self.read)


@dataclass(frozen=True)
class Trial:
    batched: Run
    one_by_one: Run

    @property
    def agreeing(self) -> int:
        return sum(
            1
            for key, read in self.batched.read.items()
            if self.one_by_one.read.get(key) == read
        )

    @property
    def compared(self) -> int:
        return len(self.batched.read.keys() & self.one_by_one.read.keys())


@dataclass(frozen=True)
class Rhythm:
    per_minute: float
    interval: float
    token_budget: int


def replay(
    proposer: Proposer,
    answers: Sequence[ToPropose],
    rhythm: Rhythm,
    batched: bool,
    clock: Clock = time.monotonic,
    sleep: Sleep = time.sleep,
) -> Run:
    run = Run()
    start = clock()
    arrivals = [start + index * 60 / rhythm.per_minute for index in range(len(answers))]
    pending: deque[int] = deque()
    arrived = 0
    while len(run.read) < len(answers):
        if len(run.calls) >= CALLS_PER_ANSWER_AT_MOST * len(answers):
            break
        now = clock()
        while arrived < len(answers) and arrivals[arrived] <= now:
            pending.append(arrived)
            arrived += 1
        if not pending:
            sleep(arrivals[arrived] - now)
            continue
        batch = _a_batch(pending, answers, rhythm.token_budget, batched)
        run.calls.append(now)
        try:
            proposed = proposer.propose([answers[index] for index in batch])
        except ProviderFailed:
            run.failed_calls += 1
            pending.extendleft(reversed(batch))
        else:
            answered = clock()
            by_key = {answer.key: answer for answer in proposed.answers}
            for index in reversed(batch):
                found = by_key.get(answers[index].key)
                if found is None:
                    pending.appendleft(index)
                    continue
                run.delays[found.key] = answered - arrivals[index]
                run.read[found.key] = _read_as(found)
        sleep(max(0.0, now + rhythm.interval - clock()))
    return run


def _a_batch(
    pending: deque[int],
    answers: Sequence[ToPropose],
    token_budget: int,
    batched: bool,
) -> list[int]:
    batch = [pending.popleft()]
    tokens = answers[batch[0]].tokens
    while batched and pending and tokens + answers[pending[0]].tokens <= token_budget:
        tokens += answers[pending[0]].tokens
        batch.append(pending.popleft())
    return batch


def _read_as(proposed: ProposedAnswer) -> str:
    return str(proposed.level or proposed.verdict or "nothing")


def try_the_provider(
    proposer: Proposer,
    answers: Sequence[ToPropose],
    rhythm: Rhythm,
    clock: Clock = time.monotonic,
    sleep: Sleep = time.sleep,
) -> Trial:
    return Trial(
        replay(proposer, answers, rhythm, True, clock, sleep),
        replay(proposer, answers, rhythm, False, clock, sleep),
    )


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("answers", type=Path, help="the fictional answers, in JSON")
    parser.add_argument(
        "--per-minute",
        type=float,
        default=PEAK_ANSWERS_PER_MINUTE,
        help="answers sent a minute (default: a common question's peak, 4)",
    )


def main(arguments: argparse.Namespace, settings: Settings) -> int:
    settings.require("Trying the AI provider", *PROVIDER_SETTINGS)
    answers = read_answers(arguments.answers)
    proposer = ProviderProposer(
        settings.ai_provider_url,
        settings.ai_provider_model,
        settings.ai_provider_key,
        answers.levels,
    )
    rhythm = Rhythm(
        arguments.per_minute,
        settings.proposer_minimum_interval_seconds,
        settings.proposer_token_budget_per_call,
    )
    print(
        f"{len(answers.items)} answers, {rhythm.per_minute:g} a minute, "
        f"one call every {rhythm.interval:g} s at most, "
        f"up to {rhythm.token_budget} tokens a call"
    )
    trial = try_the_provider(proposer, answers.items, rhythm)
    for name, run in (("Batched", trial.batched), ("One by one", trial.one_by_one)):
        print(report(name, run, answers.items))
    print(
        f"The two agree on {trial.agreeing} of {trial.compared} answers"
        f" ({trial.agreeing / max(trial.compared, 1):.0%})"
    )
    return 0


def report(name: str, run: Run, answers: Sequence[ToPropose]) -> str:
    lines = [f"{name}: {len(run.calls)} calls, {run.failed_calls} failed"]
    for index, item in enumerate(answers, start=1):
        delay = run.delays.get(item.key)
        waited = "no proposal" if delay is None else f"proposed after {delay:.0f} s"
        lines.append(f"  answer {index}: {waited}, {run.read.get(item.key, '-')}")
    if run.delays:
        delays = list(run.delays.values())
        lines.append(
            f"  delays: median {statistics.median(delays):.0f} s, "
            f"longest {max(delays):.0f} s"
        )
    lines.append(f"  without a proposal: {run.unproposed(answers)}")
    return "\n".join(lines)
