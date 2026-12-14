from __future__ import annotations

from ..reading import Credit


def branch_name(credit: Credit) -> str:
    return f"the course's branch `{credit}`"
