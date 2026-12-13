from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from app.course import COMPETENCIES, Course
from app.evidence_reading import ProvisionalBand, Reading
from app.roster import Student
from app.store import EvalQuestionPayload, QuestionType

from .facts import DRAWN, CannotBeBuilt, Declared, Facts
from .fallback import fallback
from .slots import Given, Slot, Unreadable


@dataclass(frozen=True)
class Replacement:
    competency: str | None
    number: int | None
    why: str
    by: int | None

    def line(self) -> str:
        what = "missing" if self.number is None else f"question {self.number}"
        where = f" ({self.competency})" if self.competency else ""
        if self.by is None:
            done = "removed"
        elif self.number is None:
            done = f"added as question {self.by}"
        else:
            done = f"replaced by question {self.by}"
        return f"{what}{where}: {self.why}; {done}"


@dataclass(frozen=True)
class Checked:
    question_set: dict[str, Any]
    replaced: tuple[Replacement, ...]

    @property
    def passes(self) -> bool:
        return not self.replaced


@dataclass
class _Built:
    questions: list[EvalQuestionPayload] = field(default_factory=list)
    replaced: list[tuple[Given | None, str, EvalQuestionPayload | None]] = field(
        default_factory=list
    )
    without_a_link: set[str] = field(default_factory=set)

    def fill(self, slot: Slot, given: Given | None, facts: Facts) -> None:
        why = slot.problem(given, facts)
        if why is None and isinstance(given, EvalQuestionPayload):
            self.questions.append(given)
            return
        built = fallback(slot, given, facts)
        if built.point and built.type == QuestionType.SHOW and not built.follow_up_link:
            self.without_a_link.add(built.point)
        self.questions.append(built)
        self.replaced.append((given, why or "", built))

    def remove(self, given: Given, why: str) -> None:
        self.replaced.append((given, why, None))


def check(
    question_set: Mapping[str, Any],
    student: Student,
    record: Reading,
    course: Course,
    anchors: Mapping[str, str],
) -> Checked:
    raw = question_set.get("questions")
    if not isinstance(raw, list):
        raise CannotBeBuilt("the file holds no list of questions")
    try:
        declared = Declared.model_validate(question_set)
    except ValidationError as error:
        raise CannotBeBuilt(
            f"the set's declarations are unreadable: {error}"
        ) from error
    facts = Facts.of(course, student, record, anchors, declared)
    built = _build([_read(q) for q in raw], facts)
    facts = facts.without_a_link_also(built.without_a_link)
    failing_again = _build(built.questions, facts).replaced
    if failing_again:
        raise CannotBeBuilt(
            "its fallback questions fail too: "
            + "; ".join(why for _, why, _ in failing_again)
        )
    numbered = (
        built.questions
        if not built.replaced
        else [
            q.model_copy(update={"number": n}) for n, q in enumerate(built.questions, 1)
        ]
    )
    position = {id(q): n for n, q in enumerate(built.questions, 1)}
    return Checked(
        {
            "questions": [
                q.model_dump(mode="json", exclude_none=True) for q in numbered
            ],
            "promised": declared.promised,
            "settled": declared.settled,
            "without_a_link": sorted(facts.without_a_link),
        },
        tuple(
            Replacement(
                given.competency if given else (by.competency if by else None),
                given.number if given else None,
                why,
                None if by is None else position[id(by)],
            )
            for given, why, by in built.replaced
        ),
    )


def _read(raw: Any) -> Given:
    try:
        return EvalQuestionPayload.model_validate(raw)
    except ValidationError as error:
        held = raw if isinstance(raw, dict) else {}
        competency, number = held.get("competency"), held.get("number")
        return Unreadable(
            competency if isinstance(competency, str) else None,
            number if isinstance(number, int) else None,
            f"it is unreadable: {error.errors()[0]['msg']}",
        )


def _build(given: Sequence[Given], facts: Facts) -> _Built:
    built = _Built()
    by_competency: dict[str, list[Given]] = {c: [] for c in COMPETENCIES}
    reached = 0
    for index, question in enumerate(given):
        is_last = index == len(given) - 1
        if _is_changed_constraint(question):
            if not is_last:
                built.remove(question, "the changed constraint is not last in the set")
            continue
        competency = question.competency
        if competency is None or competency not in COMPETENCIES:
            built.remove(question, f"{competency} is no Competency")
            continue
        at = COMPETENCIES.index(competency)
        if at < reached:
            built.remove(
                question, f"it comes after the questions of {COMPETENCIES[reached]}"
            )
        else:
            reached = at
            by_competency[competency].append(question)
    for competency in COMPETENCIES:
        _build_competency(competency, by_competency[competency], facts, built)
    last = given[-1] if given and _is_changed_constraint(given[-1]) else None
    towards = facts.group.changed_constraint.towards
    built.fill(Slot(towards, QuestionType.CHANGED_CONSTRAINT), last, facts)
    return built


def _is_changed_constraint(question: Given) -> bool:
    return (
        isinstance(question, EvalQuestionPayload)
        and question.type == QuestionType.CHANGED_CONSTRAINT
    )


def _type(question: Given) -> QuestionType | None:
    return question.type if isinstance(question, EvalQuestionPayload) else None


def _build_competency(
    competency: str, given: list[Given], facts: Facts, built: _Built
) -> None:
    common_point = facts.group.common_questions[competency].point
    first = given[0] if given and _type(given[0]) == QuestionType.COMMON else None
    built.fill(Slot(competency, QuestionType.COMMON, common_point), first, facts)
    rest = given[1:] if first else given
    justifications = [q for q in rest if _type(q) == QuestionType.JUSTIFICATION]
    drawn = [
        q
        for q in rest
        if _type(q) not in (QuestionType.COMMON, QuestionType.JUSTIFICATION)
    ]
    for question in rest:
        if _type(question) == QuestionType.COMMON:
            built.remove(question, f"it is a second common question in {competency}")
    targets = _drawn_points(competency, drawn, facts)
    for n, point in enumerate(targets):
        slot = Slot(
            competency,
            facts.type_for(competency, point),
            point,
            facts.level(competency, point),
        )
        built.fill(slot, drawn[n] if n < len(drawn) else None, facts)
    for question in drawn[len(targets) :]:
        built.remove(
            question,
            f"{competency} draws {len(targets)} questions, and this one is more",
        )
    _build_justification(competency, rest, justifications, facts, built)


def _build_justification(
    competency: str,
    rest: list[Given],
    justifications: list[Given],
    facts: Facts,
    built: _Built,
) -> None:
    if facts.band(competency) != ProvisionalBand.SOLID_TO_BE_JUSTIFIED:
        for question in justifications:
            built.remove(question, f"no justification is due in {competency}")
        return
    last = rest[-1] if rest and _type(rest[-1]) == QuestionType.JUSTIFICATION else None
    for question in justifications:
        if question is not last:
            built.remove(
                question, f"the justification question is not last in {competency}"
            )
    point = facts.basic_point(competency)
    slot = Slot(
        competency, QuestionType.JUSTIFICATION, point, facts.level(competency, point)
    )
    built.fill(slot, last, facts)


def _drawn_points(competency: str, drawn: list[Given], facts: Facts) -> list[str]:
    common_point = facts.group.common_questions[competency].point
    points = list(facts.points(competency))
    settled = [p for p in facts.declared.settled if p in points and p != common_point]
    ranks = facts.ranks(competency)
    candidates = [p for p in points if p != common_point and p not in settled]
    given_points = [
        q.point for q in drawn if isinstance(q, EvalQuestionPayload) and q.type in DRAWN
    ]

    def order(point: str) -> tuple[int, int]:
        at = (
            given_points.index(point)
            if point in given_points
            else len(points) + points.index(point)
        )
        return ranks[point], at

    wanted = 1 if settled and len(drawn) <= 1 else 2
    return sorted(candidates, key=order)[:wanted]
