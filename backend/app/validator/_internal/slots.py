from __future__ import annotations

from dataclasses import dataclass

from app.store import EvalQuestionPayload, QuestionType

from .facts import DRAWN, NEEDS_WORK, Facts
from .wording import leaked, names_a_project, sentences

WITH_A_SECTION = (*DRAWN, QuestionType.JUSTIFICATION)


@dataclass(frozen=True)
class Unreadable:
    competency: str | None
    number: int | None
    why: str


Given = EvalQuestionPayload | Unreadable


@dataclass(frozen=True)
class Slot:
    competency: str
    type: QuestionType
    point: str | None = None
    level: str | None = None

    def problem(self, given: Given | None, facts: Facts) -> str | None:
        if given is None:
            return f"there is no {self._what}"
        if isinstance(given, Unreadable):
            return given.why
        return next(
            (
                found
                for check in (
                    self._aim,
                    self._word_for_word,
                    self._warning,
                    _missing_field,
                    _written_without_a_link,
                    _section,
                    _leak,
                    _project,
                )
                if (found := check(given, facts))
            ),
            None,
        )

    @property
    def _what(self) -> str:
        if self.type == QuestionType.CHANGED_CONSTRAINT:
            return "changed constraint"
        on = f" on {self.point}" if self.point else ""
        return f"question of type {self.type}{on} in {self.competency}"

    def _aim(self, q: EvalQuestionPayload, facts: Facts) -> str | None:
        if q.competency != self.competency:
            return f"it is in {q.competency}, where the set calls for a {self._what}"
        if q.type != self.type:
            return f"it is of type {q.type}, where the set calls for a {self._what}"
        if self.point is None or q.point == self.point:
            if self.type in DRAWN and self.level and q.reading_day_level != self.level:
                return (
                    f"its Reading Day level is {q.reading_day_level}, "
                    f"the record's is {self.level}"
                )
            return None
        if q.point not in facts.points(self.competency):
            return f"{q.point} is no point of {self.competency}"
        return f"it aims at {q.point}, where the set calls for a {self._what}"

    def _word_for_word(self, q: EvalQuestionPayload, facts: Facts) -> str | None:
        if self.type == QuestionType.COMMON:
            held = facts.group.common_questions[self.competency].wording
            what = "common question"
        elif self.type == QuestionType.CHANGED_CONSTRAINT:
            held, what = facts.group.changed_constraint.wording, "changed constraint"
        else:
            return None
        return (
            None if q.wording == held else f"it is not the Group's {what} word for word"
        )

    def _warning(self, q: EvalQuestionPayload, facts: Facts) -> str | None:
        if self.type != QuestionType.JUSTIFICATION or NEEDS_WORK in q.wording:
            return None
        return f"it does not warn that without a justification the Band is {NEEDS_WORK}"


def _missing_field(q: EvalQuestionPayload, facts: Facts) -> str | None:
    missing = [
        f"an expectation at {k}"
        for k in facts.expectation_keys(q.type)
        if not q.expectation.get(k, "").strip()
    ]
    without_a_link = q.type == QuestionType.SHOW and q.point in facts.without_a_link
    if not without_a_link:
        missing += ["a follow-up"] if not (q.follow_up or "").strip() else []
        if q.type == QuestionType.SHOW and not (q.follow_up_link or "").strip():
            missing.append("the link its follow-up is written from")
    if not (q.follow_up_fallback or "").strip():
        missing.append("a fallback wording for its follow-up")
    if q.type in WITH_A_SECTION and not (q.section or "").strip():
        missing.append("the section it cites")
    return f"it lacks {', '.join(missing)}" if missing else None


def _written_without_a_link(q: EvalQuestionPayload, facts: Facts) -> str | None:
    if q.type != QuestionType.SHOW or q.point not in facts.without_a_link:
        return None
    if (q.follow_up or "").strip() or (q.follow_up_link or "").strip():
        return (
            "it carries a written follow-up, though the Self-assessment gives "
            f"no link for {q.point}"
        )
    return None


def _section(q: EvalQuestionPayload, facts: Facts) -> str | None:
    if not q.section or facts.has_section(q.competency, q.section):
        return None
    return f"it cites the section {q.section}, which {q.competency} does not hold"


def wordings(q: EvalQuestionPayload) -> list[str]:
    return [w for w in (q.wording, q.follow_up, q.follow_up_fallback) if w]


def _leak(q: EvalQuestionPayload, facts: Facts) -> str | None:
    if leaked(wordings(q), facts.anchor_sentences):
        return "its wording holds a sentence of the Banding Anchors"
    own = [s for text in q.expectation.values() for s in sentences(text, facts.names)]
    if leaked(wordings(q), own):
        return "its wording holds a sentence of its expectation"
    return None


def _project(q: EvalQuestionPayload, facts: Facts) -> str | None:
    if q.type == QuestionType.COURSE_MATERIAL:
        return None
    named = names_a_project(wordings(q), facts.other_projects)
    return None if named is None else f"it is on {named}, another Group's project"
