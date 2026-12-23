from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from .proposer import AnswerKey
from .reading import Waiting

LOAN_LASTS = timedelta(minutes=3)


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
        self._latest_loan: dict[AnswerKey, Loan] = {}

    def join(self, answers: Iterable[Waiting]) -> None:
        self._unproposed = sorted(
            [*self._unproposed, *answers],
            key=lambda w: (w.sent_at, w.item.key.github_id),
        )

    def lend(self, now: datetime) -> Loan | None:
        answers: list[Waiting] = []
        tokens = 0
        for waiting in self._unproposed:
            if self._on_loan(waiting, now):
                continue
            tokens += waiting.item.tokens
            if answers and tokens > self._token_budget:
                break
            answers.append(waiting)
        if not answers:
            return None
        loan = Loan(uuid4().hex, tuple(answers), now + LOAN_LASTS)
        self._loans[loan.id] = loan
        self._latest_loan |= {w.item.key: loan for w in answers}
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
        self._latest_loan = {
            key: latest
            for key, latest in self._latest_loan.items()
            if latest is not loan and key not in first_proposed
        }
        return first_proposed

    def _on_loan(self, waiting: Waiting, now: datetime) -> bool:
        latest = self._latest_loan.get(waiting.item.key)
        return latest is not None and now < latest.ends_at
