from __future__ import annotations

import re
from collections.abc import Sequence

from app.store import Verdict

from .proposer import Proposed, ProposedAnswer, ToPropose

SHORTEST_KEY_WORD = 4
SURE = 1.0


def key_words(text: str) -> frozenset[str]:
    return frozenset(
        word
        for word in re.findall(r"[a-z]+", text.lower())
        if len(word) >= SHORTEST_KEY_WORD
    )


def first_sentence(text: str) -> str | None:
    found = re.match(r"\s*([^.!?\n]*[.!?]?)", text)
    sentence = found.group(1).strip() if found else ""
    return sentence or None


class FakeProposer:
    def __init__(self, levels: Sequence[str]):
        self._levels = tuple(levels)

    def propose(self, batch: Sequence[ToPropose]) -> Proposed:
        answers = [self._one(item) for item in batch]
        summaries: dict[int, str] = {}
        for item, proposed in zip(batch, answers, strict=True):
            summaries[item.key.github_id] = (
                f"Answered question {item.key.question}"
                f"{' (its follow-up)' if item.key.follow_up else ''}.\n"
                f"Read as {proposed.level or proposed.verdict}."
            )
        return Proposed(answers, summaries)

    def _one(self, item: ToPropose) -> ProposedAnswer:
        found = key_words(
            f"{item.answer} {item.first_answer or ''} {item.link_content or ''}"
        )
        link_read = item.link_content is not None
        quote = None if item.dont_know else first_sentence(item.answer)
        if item.question.type.takes_a_verdict:
            share = max(
                (_share(found, text) for text in item.question.expectation.values()),
                default=0.0,
            )
            verdict = Verdict.YES if share == 1 else Verdict.NOT_YET
            return ProposedAnswer(
                item.key,
                item.question.point,
                None,
                verdict,
                quote,
                SURE if verdict == Verdict.YES else 1 - share,
                link_read,
            )
        reached = self._reached(found, item.question.expectation)
        if item.link_after_the_reading_day:
            reached = min(reached, len(self._levels) - 2)
        return ProposedAnswer(
            item.key,
            item.question.point,
            self._levels[reached],
            None,
            quote,
            self._certainty(found, item.question.expectation, reached),
            link_read,
        )

    def _reached(self, found: frozenset[str], expectation: dict[str, str]) -> int:
        return next(
            (
                index
                for index in range(len(self._levels) - 1, 0, -1)
                if _share(found, expectation.get(self._levels[index], "")) == 1
            ),
            0,
        )

    def _certainty(
        self, found: frozenset[str], expectation: dict[str, str], reached: int
    ) -> float:
        if reached + 1 >= len(self._levels):
            return SURE
        return 1 - _share(found, expectation.get(self._levels[reached + 1], ""))


def _share(found: frozenset[str], expected: str) -> float:
    wanted = key_words(expected)
    if not wanted:
        return 0.0
    return len(wanted & found) / len(wanted)
