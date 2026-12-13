from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

CHARACTERS_PER_TOKEN = 4
TOKENS_KEPT = 3_000
CUT_MARK = "\n[cut here: the rest is not read]"


@dataclass(frozen=True)
class LinkContent:
    text: str
    changed_at: datetime | None

    def dated_after(self, instant: datetime) -> bool:
        return self.changed_at is not None and self.changed_at > instant


def cut(text: str, changed_at: datetime | None) -> LinkContent:
    kept = TOKENS_KEPT * CHARACTERS_PER_TOKEN
    if len(text) <= kept:
        return LinkContent(text, changed_at)
    return LinkContent(text[:kept] + CUT_MARK, changed_at)


def pull_request_text(
    number: int, title: str, description: str, changes: list[tuple[str, str]]
) -> str:
    files = "\n\n".join(f"--- {path}\n{diff}" for path, diff in changes)
    return f"Pull request {number}: {title}\n\n{description}\n\nChanges:\n{files}"
