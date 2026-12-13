from __future__ import annotations

from app.store import EvalQuestionPayload, QuestionType, Verdict

from .facts import NEEDS_WORK, Facts
from .slots import VERDICT_TYPES, Given, Slot
from .wording import leaked, plain, sentences

_VERDICT_EXPECTATION = {
    QuestionType.JUSTIFICATION: {
        Verdict.YES: "The answer justifies the point, as its proof asks.",
        Verdict.NOT_YET: "The answer does not justify the point yet.",
    },
    QuestionType.CHANGED_CONSTRAINT: {
        Verdict.YES: "The answer moves the design towards the top Band.",
        Verdict.NOT_YET: "The answer does not move the design yet.",
    },
}


def fallback(slot: Slot, given: Given | None, facts: Facts) -> EvalQuestionPayload:
    proof, to_get_there = _proof_and_to_get_there(slot, given, facts)
    wording = _wording(slot, proof, to_get_there, facts)
    link = _link(slot, given, facts)
    follow_up, fallback_wording = _follow_ups(slot, proof, link)
    question = EvalQuestionPayload(
        number=given.number if isinstance(given, EvalQuestionPayload) else 0,
        competency=slot.competency,
        point=slot.point,
        reading_day_level=slot.level,
        type=slot.type,
        section=(facts.section_of(slot.competency, slot.point) if slot.point else None),
        wording=wording,
        expectation={},
        follow_up=follow_up,
        follow_up_fallback=fallback_wording,
        follow_up_link=link,
    )
    return question.model_copy(
        update={"expectation": _expectation(slot, given, question, facts)}
    )


def _proof_and_to_get_there(
    slot: Slot, given: Given | None, facts: Facts
) -> tuple[str, str]:
    if slot.point is None:
        return "", ""
    point = facts.points(slot.competency)[slot.point]
    proof = plain(point.proof_html) or plain(point.statement_html)
    level = slot.level
    if level is None and isinstance(given, EvalQuestionPayload):
        level = given.reading_day_level
    if level not in point.to_get_there_html:
        level = facts.level_ids[0]
    return proof, plain(point.to_get_there_html.get(level)) or proof


def _wording(slot: Slot, proof: str, to_get_there: str, facts: Facts) -> str:
    match slot.type:
        case QuestionType.COMMON:
            return facts.group.common_questions[slot.competency].wording
        case QuestionType.CHANGED_CONSTRAINT:
            return facts.group.changed_constraint.wording
        case QuestionType.SHOW:
            return f"Show where your Evidence Project holds this proof: {proof}"
        case QuestionType.APPLY:
            return (
                "Apply it to your Evidence Project. The course material says how to "
                f"get there: {to_get_there} What would you change, and what would "
                f"then show it? {proof}"
            )
        case QuestionType.COURSE_MATERIAL:
            return (
                f"From the course material: {to_get_there} Explain how you would do "
                f"it, and what would then show it: {proof}"
            )
        case _:
            return (
                f"In {slot.competency}, Solid's criteria are there and the Basic "
                f"point {slot.point} is not. Justify it: {proof} Without a "
                f"justification, the Band is {NEEDS_WORK}."
            )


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
    facts.without_a_link.add(slot.point or "")
    return None


def _follow_ups(slot: Slot, proof: str, link: str | None) -> tuple[str | None, str]:
    if slot.type == QuestionType.SHOW:
        written = (
            None
            if link is None
            else f"In the link you gave in your Self-assessment, show where: {proof}"
        )
        return written, f"In the link you gave, show where: {proof}"
    if slot.point is None:
        desk = "At the desk: which part of your answer would you change first, and why?"
    else:
        desk = f"At the desk: what in your answer would show this? {proof}"
    return desk, desk


def _expectation(
    slot: Slot, given: Given | None, question: EvalQuestionPayload, facts: Facts
) -> dict[str, str]:
    if slot.type in VERDICT_TYPES:
        keys = [v.value for v in Verdict]
    else:
        keys = list(facts.level_ids)
    if isinstance(given, EvalQuestionPayload):
        kept = {k: given.expectation.get(k, "").strip() for k in keys}
        own = [s for text in kept.values() for s in sentences(text, facts.names)]
        wordings = [
            question.wording,
            question.follow_up or "",
            question.follow_up_fallback or "",
        ]
        if all(kept.values()) and not leaked(wordings, own):
            return kept
    if slot.type in VERDICT_TYPES:
        return {v.value: text for v, text in _VERDICT_EXPECTATION[slot.type].items()}
    return {
        level.id: (
            f"An answer at the level '{level.label}' of the Scale, "
            "read against the point's proof."
        )
        for level in facts.course.scale.levels
    }
