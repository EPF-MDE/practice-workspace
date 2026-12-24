from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from functools import cached_property

from pydantic import BaseModel, ConfigDict

from app.band import BASIC, at_the_edge
from app.content import Page, Point
from app.course import COMPETENCIES, Course, EvalGroup
from app.course import QuestionType as CourseQuestionType
from app.evidence_reading import (
    EvidenceRecord,
    FactsLost,
    NoRecord,
    NothingToRead,
    ProvisionalBand,
    Reading,
    Verification,
)
from app.roster import Student
from app.store import QuestionType, Verdict

from .wording import sentences

DRAWN_IN_ORDER = (
    QuestionType.COURSE_MATERIAL,
    QuestionType.APPLY,
    QuestionType.SHOW,
)
NEEDS_WORK = ProvisionalBand.NEEDS_WORK.value
_BY_COURSE_TYPE = {
    CourseQuestionType.SHOW: QuestionType.SHOW,
    CourseQuestionType.APPLY_TO_THE_EVIDENCE_PROJECT: QuestionType.APPLY,
    CourseQuestionType.ON_THE_COURSE_MATERIAL: QuestionType.COURSE_MATERIAL,
}
PROMISED, DECLARED_OR_AT_THE_EDGE, ANY_OTHER = 0, 1, 2


class CannotBeBuilt(ValueError):
    pass


class Declared(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    promised: list[str] = []
    settled: list[str] = []
    without_a_link: list[str] = []


@dataclass(frozen=True)
class Facts:
    course: Course
    student: Student
    record: EvidenceRecord | NothingToRead
    anchors: Mapping[str, str]
    declared: Declared
    without_a_link: frozenset[str]

    @classmethod
    def of(
        cls,
        course: Course,
        student: Student,
        record: Reading,
        anchors: Mapping[str, str],
        declared: Declared,
    ) -> Facts:
        if course.eval is None:
            raise CannotBeBuilt("the Course folder has no Eval")
        if isinstance(record, NoRecord):
            raise CannotBeBuilt("there is no Evidence reading record")
        if isinstance(record, FactsLost):
            raise CannotBeBuilt("the Evidence reading record's facts are lost")
        if not any(g.name == student.group for g in course.eval.groups):
            raise CannotBeBuilt(f"the Eval holds no Group {student.group}")
        facts = cls(
            course,
            student,
            record,
            anchors,
            declared,
            frozenset(declared.without_a_link),
        )
        facts.ranks(COMPETENCIES[0])
        return facts

    def without_a_link_also(self, points: Collection[str]) -> Facts:
        return replace(self, without_a_link=self.without_a_link | set(points))

    @cached_property
    def group(self) -> EvalGroup:
        assert self.course.eval is not None
        return next(g for g in self.course.eval.groups if g.name == self.student.group)

    @cached_property
    def nothing_to_read(self) -> bool:
        return isinstance(self.record, NothingToRead)

    @cached_property
    def level_ids(self) -> tuple[str, ...]:
        return tuple(level.id for level in self.course.scale.levels)

    @cached_property
    def names(self) -> frozenset[str]:
        held = {
            n for level in self.course.scale.levels for n in (level.id, level.label)
        }
        return frozenset(n.lower() for n in held | {b.value for b in ProvisionalBand})

    @cached_property
    def anchor_sentences(self) -> tuple[str, ...]:
        return tuple(
            s for text in self.anchors.values() for s in sentences(text, self.names)
        )

    @cached_property
    def other_projects(self) -> tuple[str, ...]:
        return tuple(
            group.upstream.split("/")[-1]
            for name, group in self.course.groups.items()
            if name != self.student.group and group.upstream
        )

    def page(self, competency: str) -> Page:
        return self.course.competencies[competency].content.for_group(
            self.student.group
        )

    def points(self, competency: str) -> dict[str, Point]:
        return {p.id: p for p in self.page(competency).points}

    def section_of(self, competency: str, point: str) -> str | None:
        return next(
            (
                step.id
                for step in self.page(competency).steps
                if any(isinstance(b, Point) and b.id == point for b in step.blocks)
            ),
            None,
        )

    def has_section(self, competency: str, section: str) -> bool:
        return any(step.id == section for step in self.page(competency).steps)

    def level(self, competency: str, point: str) -> str | None:
        if isinstance(self.record, NothingToRead):
            return None
        return self.record.competency(competency).point(point).reading_day_level

    def expectation_keys(self, of_type: QuestionType) -> tuple[str, ...]:
        if of_type.takes_a_verdict:
            return tuple(v.value for v in Verdict)
        return self.level_ids

    def type_for(self, competency: str, point: str) -> QuestionType:
        level = self.level(competency, point)
        if level is None:
            return QuestionType.COURSE_MATERIAL
        assert self.course.eval is not None
        return _BY_COURSE_TYPE[self.course.eval.question_types[level]]

    def band(self, competency: str) -> ProvisionalBand | None:
        if isinstance(self.record, NothingToRead):
            return None
        return self.record.competency(competency).provisional_band

    def ranks(self, competency: str) -> dict[str, int]:
        return self._ranks[competency]

    @cached_property
    def _ranks(self) -> dict[str, dict[str, int]]:
        return {c: self._ranked(c) for c in COMPETENCIES}

    def _ranked(self, competency: str) -> dict[str, int]:
        points = self.points(competency)
        promised = set(self.declared.promised)
        if isinstance(self.record, NothingToRead):
            return {
                p: PROMISED if p in promised else DECLARED_OR_AT_THE_EDGE
                for p in points
            }
        try:
            held = self.record.competency(competency)
            records = {p: held.point(p) for p in points}
            levels = {
                p: self.level_ids.index(r.reading_day_level) for p, r in records.items()
            }
        except (KeyError, ValueError) as error:
            raise CannotBeBuilt(
                f"the record does not read {competency}: {error}"
            ) from error
        edge = at_the_edge(
            levels,
            {p: point.band for p, point in points.items()},
            len(self.level_ids) - 1,
        )
        return {
            p: PROMISED
            if p in promised
            else DECLARED_OR_AT_THE_EDGE
            if p in edge
            or records[p].verification == Verification.DECLARED_NOT_VERIFIED
            else ANY_OTHER
            for p in points
        }

    def basic_point(self, competency: str) -> str:
        basic = [
            p for p, point in self.points(competency).items() if point.band == BASIC
        ]
        if not basic:
            raise CannotBeBuilt(f"{competency} has no Basic point to justify")
        lowest = [p for p in basic if self.level(competency, p) == self.level_ids[0]]
        return (lowest or basic)[0]
