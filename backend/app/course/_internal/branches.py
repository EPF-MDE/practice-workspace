from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CourseBranches:
    prefix: str | None = None
    fallbacks: tuple[str, ...] = ()


def branch_problems(
    file: str, group: str, branches: CourseBranches, upstream: str | None
) -> list[str]:
    if not branches.fallbacks:
        return []
    where = f"{file}: Group '{group}'"
    if branches.prefix is None or upstream is None:
        return [
            f"{where}: fallback_branches needs course_branch_prefix and upstream, "
            "the repository the Fallback Branches are on"
        ]
    return [
        f"{where}: the Fallback Branch '{name}' does not start with "
        f"course_branch_prefix '{branches.prefix}'"
        for name in branches.fallbacks
        if not name.startswith(branches.prefix)
    ]
