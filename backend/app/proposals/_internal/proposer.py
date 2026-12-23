from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from app.store import DefocusPayload, EvalQuestionPayload, Verdict

CHARACTERS_PER_TOKEN = 4


@dataclass(frozen=True)
class AnswerKey:
    github_id: int
    question_set_version: int
    question: int
    follow_up: bool


@dataclass(frozen=True)
class ToPropose:
    key: AnswerKey
    question: EvalQuestionPayload
    asked: str
    answer: str
    dont_know: bool
    link: str | None
    link_content: str | None
    defocus: tuple[DefocusPayload, ...]
    first_answer: str | None = None
    link_after_the_reading_day: bool = False

    @property
    def tokens(self) -> int:
        texts = (
            self.asked,
            self.question.wording,
            *self.question.expectation.values(),
            self.answer,
            self.link or "",
            self.link_content or "",
            self.first_answer or "",
        )
        return sum(len(text) for text in texts) // CHARACTERS_PER_TOKEN + 1


@dataclass(frozen=True)
class ProposedAnswer:
    key: AnswerKey
    point: str | None
    level: str | None
    verdict: Verdict | None
    quote: str | None
    certainty: float
    link_read: bool = False


@dataclass(frozen=True)
class Proposed:
    answers: Sequence[ProposedAnswer]
    summaries: Mapping[int, str]


class Proposer(Protocol):
    def propose(self, batch: Sequence[ToPropose]) -> Proposed: ...


@dataclass(frozen=True)
class ClaudeCode:
    key: str = field(repr=False)
