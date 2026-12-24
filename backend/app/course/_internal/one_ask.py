from __future__ import annotations

import re
from itertools import pairwise

_QUESTION_MARK = re.compile(r"\?+(?!\w)")
_NUMBERED_ITEM = re.compile(
    r"(?:^\s*|[.:;,?!]\s+|\band\s+|(?=\())\(?(\d+)[.)]\s", re.MULTILINE
)


def more_than_one_ask(wording: str) -> str | None:
    marks = len(_QUESTION_MARK.findall(wording))
    found = [f"{marks} question marks"] if marks > 1 else []
    if ("1", "2") in pairwise(_NUMBERED_ITEM.findall(wording)):
        found.append("a numbered list")
    return f"it holds {' and '.join(found)}" if found else None
