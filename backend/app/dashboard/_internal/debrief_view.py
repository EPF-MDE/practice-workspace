from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from pydantic import BaseModel

from app.course import Course
from app.store import Record

from .debrief import PointKey, students_levels

FEWEST_STUDENTS_SHOWN = 3


class LevelCountOut(BaseModel):
    level: str
    label: str
    students: int


class PointLevelsOut(BaseModel):
    point: str
    statement_html: str
    levels: list[LevelCountOut] | None
    pending: int


class CompetencyLevelsOut(BaseModel):
    competency: str
    title: str
    points: list[PointLevelsOut]


class DebriefViewOut(BaseModel):
    group: str
    fewest_students_shown: int
    competencies: list[CompetencyLevelsOut]


def levels_per_point(
    course: Course, group: str, records: Iterable[tuple[Record, int | None]]
) -> DebriefViewOut:
    at_level: Counter[tuple[PointKey, str]] = Counter()
    pending: Counter[PointKey] = Counter()
    for record, version in records:
        kept = students_levels(record, version, course.scale)
        at_level.update((point, level) for point, (level, _) in kept.levels.items())
        pending.update(kept.pending_on_a_point)
    return DebriefViewOut(
        group=group,
        fewest_students_shown=FEWEST_STUDENTS_SHOWN,
        competencies=[
            CompetencyLevelsOut(
                competency=competency.id,
                title=competency.title,
                points=[
                    PointLevelsOut(
                        point=point.id,
                        statement_html=point.statement_html,
                        levels=_levels(course, (competency.id, point.id), at_level),
                        pending=pending[(competency.id, point.id)],
                    )
                    for point in competency.content.for_group(group).points
                ],
            )
            for competency in course.competencies.values()
            if group in competency.content.group_block_ids
        ],
    )


def _levels(
    course: Course, point: PointKey, at_level: Counter[tuple[PointKey, str]]
) -> list[LevelCountOut] | None:
    counts = [
        LevelCountOut(
            level=level.id, label=level.label, students=at_level[(point, level.id)]
        )
        for level in course.scale.levels
    ]
    if sum(count.students for count in counts) < FEWEST_STUDENTS_SHOWN:
        return None
    return counts
