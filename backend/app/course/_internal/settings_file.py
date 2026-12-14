from __future__ import annotations

from collections import Counter
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    field_validator,
    model_validator,
)

from .branches import CourseBranches, branch_problems
from .competencies import competency_problems
from .toml_file import read_toml

SETTINGS_FILE = "course.toml"
BLOCK_ID = r"^[A-Za-z][\w-]*$"
REPOSITORY = r"^[\w.-]+/[\w.-]+$"


class WhenNoneDeclared(StrEnum):
    ROSTER = "roster"
    NOTHING = "nothing"


class GroupSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    block: str = Field(pattern=BLOCK_ID)
    upstream: str | None = Field(default=None, pattern=REPOSITORY)
    course_branch_prefix: str | None = Field(default=None, min_length=1)
    fallback_branches: tuple[Annotated[str, Field(min_length=1)], ...] = ()

    @property
    def branches(self) -> CourseBranches:
        return CourseBranches(self.course_branch_prefix, self.fallback_branches)


class CompetencySettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    title: str = Field(min_length=1)
    minutes: PositiveInt
    show_changed_files: bool = False


class LevelSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    label: str = Field(min_length=1)


class CalendarSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    time_zone: str
    close: datetime
    reading_day: datetime

    @field_validator("time_zone")
    @classmethod
    def _a_known_time_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"'{value}' is no IANA time zone") from error
        return value

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.time_zone)

    @property
    def closes_at(self) -> datetime:
        return _in_zone_unless_told(self.close, self.zone)

    @property
    def reading_day_at(self) -> datetime:
        return _in_zone_unless_told(self.reading_day, self.zone)

    @model_validator(mode="after")
    def _the_reading_day_is_not_before_the_close(self) -> CalendarSettings:
        if self.reading_day_at < self.closes_at:
            raise ValueError("the Reading Day comes before the Close")
        return self


def _in_zone_unless_told(instant: datetime, zone: ZoneInfo) -> datetime:
    return instant if instant.tzinfo else instant.replace(tzinfo=zone)


class CourseSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    groups: tuple[GroupSettings, ...] = Field(min_length=1)
    competencies: dict[str, CompetencySettings] = {}
    levels: tuple[LevelSettings, ...]
    calendar: CalendarSettings
    read_when_none_declared: WhenNoneDeclared

    @field_validator("levels")
    @classmethod
    def _a_scale(cls, levels: tuple[LevelSettings, ...]) -> tuple[LevelSettings, ...]:
        if not levels:
            raise ValueError(
                "no Self-assessment level: list them in order, the last being the top"
            )
        ids = [level.id for level in levels]
        if len(set(ids)) != len(ids):
            raise ValueError("two Self-assessment levels share an id")
        return levels


def read_settings(folder: Path) -> tuple[CourseSettings | None, list[str]]:
    path = folder / SETTINGS_FILE
    if not path.is_file():
        return None, [f"{SETTINGS_FILE}: missing from the Course folder {folder}"]
    settings, problems = read_toml(path, CourseSettings, "setting of a Course")
    if settings is None:
        return None, problems
    problems = _duplicates(settings) + [
        problem
        for group in settings.groups
        for problem in branch_problems(
            SETTINGS_FILE, group.name, group.branches, group.upstream
        )
    ]
    problems += competency_problems(
        set(settings.competencies),
        lambda c: f"{SETTINGS_FILE}: no [competencies.{c}], so {c} has no title",
        lambda c: f"{SETTINGS_FILE}: [competencies.{c}] is no Competency of the Engine",
    )
    return (None, problems) if problems else (settings, [])


def _duplicates(settings: CourseSettings) -> list[str]:
    problems = []
    for key in ("name", "block"):
        counts = Counter(getattr(group, key) for group in settings.groups)
        problems += [
            f"{SETTINGS_FILE}: two Groups share the {key} '{value}'"
            for value, count in counts.items()
            if count > 1
        ]
    return problems
