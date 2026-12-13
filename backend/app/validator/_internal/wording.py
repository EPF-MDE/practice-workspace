from __future__ import annotations

import html
import re
from collections.abc import Collection, Iterable, Iterator

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
_LIST_MARK = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")
_TRAILING = ".!?:;, "


def normal(text: str) -> str:
    return _SPACE.sub(" ", _LIST_MARK.sub("", text)).strip().lower().rstrip(_TRAILING)


def sentences(text: str, names: Collection[str]) -> Iterator[str]:
    for part in _SENTENCE_END.split(text):
        sentence = normal(part)
        if sentence and sentence not in names:
            yield sentence


def leaked(wordings: Iterable[str], held: Iterable[str]) -> str | None:
    read = [normal(w) for w in wordings]
    return next((s for s in held if any(_holds(w, s) for w in read)), None)


def _holds(wording: str, sentence: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(sentence)}(?!\w)", wording) is not None


def names_a_project(wordings: Iterable[str], projects: Iterable[str]) -> str | None:
    for project in projects:
        named = re.compile(rf"\b{re.escape(project)}\b", re.IGNORECASE)
        if any(named.search(w) for w in wordings):
            return project
    return None


def plain(rendered: str | None) -> str:
    text = _SPACE.sub(" ", html.unescape(_TAG.sub(" ", rendered or ""))).strip()
    return text if not text or text[-1] in ".!?" else f"{text}."
