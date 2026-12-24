from __future__ import annotations

from app.closing import plain
from app.course import more_than_one_ask
from app.store import EvalQuestionPayload, QuestionType, Verdict

from .facts import NEEDS_WORK, Facts
from .slots import Given, Slot, wordings
from .wording import leaked, said_to_the_student, sentences

_VERDICT_EXPECTATION = {
    Verdict.YES: "The answer justifies the point, as its proof asks.",
    Verdict.NOT_YET: "The answer does not justify the point yet.",
}


def fallback(slot: Slot, given: Given | None, facts: Facts) -> EvalQuestionPayload:
    link = _link(slot, given, facts)
    follow_up, fallback_wording = _follow_ups(slot, link)
    question = EvalQuestionPayload(
        number=0,
        competency=slot.competency,
        point=slot.point,
        reading_day_level=slot.level,
        type=slot.type,
        section=facts.section_of(slot.competency, slot.point),
        wording=_wording(slot, facts),
        expectation={},
        follow_up=follow_up,
        follow_up_fallback=fallback_wording,
        follow_up_link=link,
    )
    return question.model_copy(
        update={"expectation": _expectation(slot, given, question, facts)}
    )


def _wording(slot: Slot, facts: Facts) -> str:
    point = facts.points(slot.competency)[slot.point]
    proof = _said(point.proof_html, slot.point)
    match slot.type:
        case QuestionType.COMMON:
            return facts.group.common_questions[slot.competency].wording
        case QuestionType.SHOW:
            return f"Show where your Evidence Project holds this proof: {proof}"
        case QuestionType.APPLY:
            return (
                "Explain how you would get this proof in your Evidence Project: "
                f"{proof}"
            )
        case QuestionType.COURSE_MATERIAL:
            return (
                "Use an example from the course material to show that you can "
                f"{_skill(_said(point.statement_html, slot.point))}"
            )
        case _:
            return (
                f"In {slot.competency}, you meet Solid's criteria, but not the Basic "
                f"point {slot.point}. Justify that point with this proof: {proof} "
                f"Without a justification, the Band is {NEEDS_WORK}."
            )


def _said(rendered: str | None, point: str) -> str:
    said = said_to_the_student(plain(rendered))
    if not said or more_than_one_ask(said):
        return f"what the course material asks for on {point}."
    return said


def _skill(statement: str) -> str:
    skill = statement.removeprefix("You can ")
    return skill if skill != statement else f"do this: {statement}"


def _link(slot: Slot, given: Given | None, facts: Facts) -> str | None:
    if slot.type != QuestionType.SHOW:
        return None
    if (
        isinstance(given, EvalQuestionPayload)
        and given.point == slot.point
        and given.follow_up_link
        and slot.point not in facts.without_a_link
    ):
        return given.follow_up_link
    return None


def _follow_ups(slot: Slot, link: str | None) -> tuple[str | None, str]:
    if slot.type == QuestionType.SHOW:
        why = "why did you do it this way?"
        written = f"In the link you gave in your Self-assessment, {why}"
        return written if link else None, f"In the link you gave, {why}"
    desk = "At the desk: what makes you sure of your answer?"
    return desk, desk


def _expectation(
    slot: Slot, given: Given | None, question: EvalQuestionPayload, facts: Facts
) -> dict[str, str]:
    keys = facts.expectation_keys(slot.type)
    if isinstance(given, EvalQuestionPayload) and given.point == slot.point:
        kept = {k: given.expectation.get(k, "").strip() for k in keys}
        own = [s for text in kept.values() for s in sentences(text, facts.names)]
        if all(kept.values()) and not leaked(wordings(question), own):
            return kept
    if slot.type.takes_a_verdict:
        return {v.value: text for v, text in _VERDICT_EXPECTATION.items()}
    return {
        level.id: (
            f"An answer at the level '{level.label}' of the Scale, "
            "read against the point's proof."
        )
        for level in facts.course.scale.levels
    }
