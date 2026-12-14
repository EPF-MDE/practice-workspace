from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

READING = "reading"
ENVIRONMENTS_SEPARATOR = "|"


class ReadingName(StrEnum):
    JOB_PRESENT = "job-present"
    RED_THEN_GREEN = "red-then-green"
    MERGE_RULE = "merge-rule"
    DEPLOY_AFTER_TESTS = "deploy-after-tests"
    ENVIRONMENTS = "environments"
    ERROR_IDENTITY = "error-identity"
    FIX_IN_PRODUCTION = "fix-in-production"
    DECLARED_LINK = "declared-link"


PARAMETERS: Mapping[ReadingName, Mapping[str, str]] = {
    ReadingName.JOB_PRESENT: {"job": "the job's name"},
    ReadingName.RED_THEN_GREEN: {},
    ReadingName.MERGE_RULE: {},
    ReadingName.DEPLOY_AFTER_TESTS: {
        "deploy": "the deploy job's name",
        "tests": "the test job's name",
    },
    ReadingName.ENVIRONMENTS: {
        "environments": f"the names, separated by {ENVIRONMENTS_SEPARATOR}"
    },
    ReadingName.ERROR_IDENTITY: {"tool": "the tool's name, as it shows in the code"},
    ReadingName.FIX_IN_PRODUCTION: {"environment": "the production environment's name"},
    ReadingName.DECLARED_LINK: {},
}


@dataclass(frozen=True)
class NamedReading:
    name: ReadingName
    parameters: Mapping[str, str] = field(default_factory=dict)

    @property
    def looks_in_repository(self) -> bool:
        return self.name is not ReadingName.DECLARED_LINK


def reading_problems(where: str, attrs: Mapping[str, str]) -> list[str]:
    known = ", ".join(ReadingName)
    named = attrs.get(READING)
    if named is None:
        return [f"{where} names no reading: add reading=<one of {known}>"]
    if named not in PARAMETERS:
        return [f"{where}: reading={named} is unknown: one of {known}"]
    expected = PARAMETERS[ReadingName(named)]
    given = {k: v for k, v in attrs.items() if k not in ("id", "band", READING)}
    takes = f"it takes {', '.join(expected)}" if expected else "it takes no parameter"
    problems = [
        f"{where}: reading={named} takes no parameter '{name}': {takes}"
        for name in given
        if name not in expected
    ]
    problems += [
        f"{where}: reading={named} needs {name}=<{what}>"
        for name, what in expected.items()
        if name not in given
    ]
    problems += [
        f"{where}: reading={named}'s {name} is empty: give {what}"
        for name, what in expected.items()
        if name in given and _empty(name, given[name])
    ]
    return problems


def environment_names(value: str) -> list[str]:
    return [
        name.strip() for name in value.split(ENVIRONMENTS_SEPARATOR) if name.strip()
    ]


def _empty(name: str, value: str) -> bool:
    if name == ReadingName.ENVIRONMENTS:
        return not environment_names(value)
    return not value.strip()


def reading_of(attrs: Mapping[str, str]) -> NamedReading | None:
    named = attrs.get(READING, "")
    if named not in PARAMETERS:
        return None
    name = ReadingName(named)
    return NamedReading(name, {k: attrs[k] for k in PARAMETERS[name] if k in attrs})
