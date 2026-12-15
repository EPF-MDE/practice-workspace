from __future__ import annotations

import re
from typing import Any

LOCKFILES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "uv.lock",
    "poetry.lock",
    "Pipfile.lock",
    "bun.lockb",
}

FIX_PR = re.compile(r"fix|correct|corrig|bug|repair|répar", re.I)
IDENTITY = re.compile(r"identify|distinct_id|set_?user", re.I)
RUNS_PAGES = 3
UPSTREAM_TTL = 15 * 60


def errors_with_identity(
    patches: dict[str, str], tools: list[str]
) -> dict[str, tuple[str, ...]]:
    added = [
        line
        for patch in patches.values()
        for line in patch.splitlines()
        if line.startswith("+")
    ]
    if not any(IDENTITY.search(line) for line in added):
        return {}
    with_identity = tuple(
        path for path, patch in patches.items() if IDENTITY.search(patch)
    )
    return {
        tool: with_identity
        for tool in tools
        if any(tool.lower() in line.lower() for line in added)
    }


def identity_lost(changed: dict[str, Any]) -> bool:
    patch = changed.get("patch")
    return (
        changed.get("status") == "removed"
        or not patch
        or any(
            line.startswith("-") and IDENTITY.search(line)
            for line in patch.splitlines()
        )
    )


def _date(iso: str | None) -> str | None:
    return iso[:10] if iso else None


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _ref_shas(
    branches: list[dict[str, Any]], pulls: list[dict[str, Any]]
) -> tuple[dict[str, str], dict[str, str]]:
    return (
        {b["name"]: b["commit"]["sha"] for b in branches},
        {str(p["number"]): p["head"]["sha"] for p in pulls},
    )
