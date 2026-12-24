from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Iterator

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
_LIST_MARK = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
_SPACE = re.compile(r"\s+")
_FIRST_PERSON = re.compile(
    r"(?<![\w/.@#-])(I am|I was|I['’]m|I|[Mm]yself|[Mm]ine|[Mm]y|[Mm]e)(?![\w/-]|\.\w)"
)
_SECOND_PERSON = {
    "i am": "you are",
    "i was": "you were",
    "i'm": "you're",
    "i": "you",
    "myself": "yourself",
    "mine": "yours",
    "my": "your",
    "me": "you",
}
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


def said_to_the_student(text: str) -> str:
    said = _FIRST_PERSON.sub(_second_person, text)
    return said if not said or said[-1] in ".!?" else f"{said}."


def _second_person(found: re.Match[str]) -> str:
    said = _SECOND_PERSON[found[0].lower().replace("’", "'")]
    before = found.string[: found.start()].rstrip()
    return said.capitalize() if not before or before[-1] in ".!?" else said
