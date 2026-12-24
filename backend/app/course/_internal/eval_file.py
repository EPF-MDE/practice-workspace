from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    PositiveInt,
    StringConstraints,
    model_validator,
)

from app.store import QuestionType as AskedType

from .competencies import COMPETENCIES, competency_problems
from .one_ask import more_than_one_ask
from .toml_file import read_toml

EVAL_FILE = "eval.toml"

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class QuestionType(StrEnum):
    SHOW = "show"
    APPLY_TO_THE_EVIDENCE_PROJECT = "apply-to-the-evidence-project"
    ON_THE_COURSE_MATERIAL = "on-the-course-material"


_AS_ASKED = {
    QuestionType.SHOW: AskedType.SHOW,
    QuestionType.APPLY_TO_THE_EVIDENCE_PROJECT: AskedType.APPLY,
    QuestionType.ON_THE_COURSE_MATERIAL: AskedType.COURSE_MATERIAL,
}


class CommonQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    point: Text
    wording: Text


class EvalGroup(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: Text
    common_questions: dict[str, CommonQuestion]

    @model_validator(mode="before")
    @classmethod
    def _no_changed_constraint(cls, given: Any) -> Any:
        if isinstance(given, dict) and "changed_constraint" in given:
            raise ValueError(
                "the Eval no longer has a changed constraint: "
                "remove [groups.changed_constraint]"
            )
        return given


class Eval(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    date: date
    break_after: Text
    rules: Text
    minutes: dict[str, PositiveInt]
    question_types: dict[str, QuestionType]
    groups: tuple[EvalGroup, ...]

    def asked_at(self, level: str) -> AskedType:
        return _AS_ASKED[self.question_types[level]]


@dataclass(frozen=True)
class CourseFacts:
    groups: tuple[str, ...]
    levels: tuple[str, ...]
    reading_day: date
    points: Callable[[str, str], Collection[str] | None]


def read_eval(folder: Path) -> tuple[Eval | None, list[str]]:
    path = folder / EVAL_FILE
    if not path.is_file():
        return None, []
    return read_toml(path, Eval, "part of an Eval")


def eval_problems(described: Eval, course: CourseFacts | None) -> list[str]:
    problems = _competency_problems(described)
    if course is None:
        return problems
    return (
        problems
        + _group_problems(described, course.groups)
        + _level_problems(described.question_types, course.levels)
        + _point_problems(described, course.points)
        + (
            [f"{EVAL_FILE}: the Eval's date comes before the Reading Day"]
            if described.date < course.reading_day
            else []
        )
    )


def _competency_problems(described: Eval) -> list[str]:
    problems = competency_problems(
        set(described.minutes),
        lambda c: f"{EVAL_FILE}: [minutes] gives {c} no minutes",
        lambda c: f"{EVAL_FILE}: [minutes] names {c}, which is no Competency",
    )
    if described.break_after not in COMPETENCIES[:-1]:
        problems.append(
            f"{EVAL_FILE}: break_after = '{described.break_after}': the break "
            f"falls after one of {', '.join(COMPETENCIES[:-1])}"
        )
    for group in described.groups:
        problems += _common_question_problems(group)
    return problems


def _common_question_problems(group: EvalGroup) -> list[str]:
    def missing(competency: str) -> str:
        return (
            f"{EVAL_FILE}: the Group {group.name} has no common question "
            f"for {competency}"
        )

    def unknown(competency: str) -> str:
        return (
            f"{EVAL_FILE}: the Group {group.name} has a common question for "
            f"{competency}, which is no Competency"
        )

    return competency_problems(set(group.common_questions), missing, unknown) + [
        f"{EVAL_FILE}: the Group {group.name}'s common question for {competency} "
        f"asks more than one thing: {why}"
        for competency, question in group.common_questions.items()
        if (why := more_than_one_ask(question.wording))
    ]


def _group_problems(described: Eval, groups: Collection[str]) -> list[str]:
    named = Counter(group.name for group in described.groups)
    return (
        [
            f"{EVAL_FILE}: the Group {name} has no common question"
            for name in groups
            if name not in named
        ]
        + [
            f"{EVAL_FILE}: names the Group {name}, which course.toml does not hold"
            for name in named
            if name not in groups
        ]
        + [
            f"{EVAL_FILE}: describes the Group {name} twice"
            for name, count in named.items()
            if count > 1
        ]
    )


def _level_problems(
    types: Mapping[str, QuestionType], levels: Collection[str]
) -> list[str]:
    return [
        f"{EVAL_FILE}: [question_types] gives the level '{level}' no question type"
        for level in levels
        if level not in types
    ] + [
        f"{EVAL_FILE}: [question_types] names the level '{level}', "
        "which is no level of the Scale"
        for level in types
        if level not in levels
    ]


def _point_problems(
    described: Eval, points: Callable[[str, str], Collection[str] | None]
) -> list[str]:
    problems = []
    for group in described.groups:
        for competency, question in group.common_questions.items():
            held = points(competency, group.name)
            if held is not None and question.point not in held:
                problems.append(
                    f"{EVAL_FILE}: the Group {group.name}'s common question for "
                    f"{competency} aims at {question.point}, "
                    f"which is no point of {competency}"
                )
    return problems
