from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from .proposer import AnswerKey
from .reading import Waiting

LOAN_LASTS = timedelta(minutes=3)
FAILURES_BEFORE_SET_ASIDE = 3


@dataclass(frozen=True)
class Loan:
    id: str
    answers: tuple[Waiting, ...]
    ends_at: datetime


class Queue:
    def __init__(self, token_budget: int):
        self._token_budget = token_budget
        self._unproposed: list[Waiting] = []
        self._loans: dict[str, Loan] = {}
        self._on_loan: dict[AnswerKey, Loan] = {}
        self._failures: Counter[AnswerKey] = Counter()

    def join(self, answers: Iterable[Waiting]) -> None:
        self._unproposed.extend(answers)

    def lend(self, now: datetime) -> Loan | None:
        self._fail([key for key, loan in self._on_loan.items() if now >= loan.ends_at])
        answers: list[Waiting] = []
        tokens = 0
        for waiting in sorted(self._unproposed, key=self._turn):
            if waiting.item.key in self._on_loan:
                continue
            tokens += waiting.item.tokens
            if answers and (tokens > self._token_budget or self._set_aside(waiting)):
                break
            answers.append(waiting)
        if not answers:
            return None
        loan = Loan(uuid4().hex, tuple(answers), now + LOAN_LASTS)
        self._loans[loan.id] = loan
        self._on_loan |= {w.item.key: loan for w in answers}
        return loan

    def loan(self, loan_id: str) -> Loan | None:
        return self._loans.get(loan_id)

    def end(self, loan: Loan, proposed: Collection[AnswerKey]) -> set[AnswerKey]:
        first_proposed = {
            w.item.key for w in self._unproposed if w.item.key in proposed
        }
        self._unproposed = [
            w for w in self._unproposed if w.item.key not in first_proposed
        ]
        for key in first_proposed:
            self._on_loan.pop(key, None)
        self._fail([key for key, current in self._on_loan.items() if current is loan])
        return first_proposed

    def take_back(self, loan: Loan) -> None:
        for waiting in loan.answers:
            del self._on_loan[waiting.item.key]

    def _fail(self, keys: Iterable[AnswerKey]) -> None:
        for key in keys:
            del self._on_loan[key]
            self._failures[key] += 1

    def _set_aside(self, waiting: Waiting) -> bool:
        return self._failures[waiting.item.key] >= FAILURES_BEFORE_SET_ASIDE

    def _turn(self, waiting: Waiting) -> tuple[int, datetime, int]:
        key = waiting.item.key
        failures = self._failures[key] if self._set_aside(waiting) else 0
        return failures, waiting.sent_at, key.github_id
