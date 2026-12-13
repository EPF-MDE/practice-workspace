from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import datetime

from app.closing import Scale
from app.follow_up import follow_up
from app.link_content import LinkContent
from app.roster import Student
from app.store import (
    Entry,
    EvalAnswerPayload,
    EvalQuestionPayload,
    ProposalPayload,
    QuestionType,
    Record,
    Verdict,
)

from .proposer import AnswerKey, ProposedAnswer, ToPropose


@dataclass(frozen=True)
class Thresholds:
    borderline_below: float
    long_defocus_seconds: int


@dataclass(frozen=True)
class Waiting:
    student: Student
    competency: str
    sent_at: datetime
    item: ToPropose


QUESTIONS_SHOWING_WORK = (QuestionType.SHOW, QuestionType.APPLY)


def reads_its_link(item: ToPropose) -> bool:
    return item.link is not None and (
        item.key.follow_up or item.question.type in QUESTIONS_SHOWING_WORK
    )


def with_link_content(
    waiting: Waiting, content: LinkContent | None, reading_day_at: datetime | None
) -> Waiting:
    if content is None:
        return waiting
    after = reading_day_at is not None and content.dated_after(reading_day_at)
    item = replace(
        waiting.item, link_content=content.text, link_after_the_reading_day=after
    )
    return replace(waiting, item=item)


def key_of(student: Student, answer: EvalAnswerPayload | ProposalPayload) -> AnswerKey:
    return AnswerKey(
        student.github_id,
        answer.question_set_version,
        answer.question,
        answer.follow_up,
    )


def unproposed(record: Record) -> Iterator[Waiting]:
    proposed = {key_of(record.student, p.payload) for p in record.all(ProposalPayload)}
    for entry in record.all(EvalAnswerPayload):
        if key_of(record.student, entry.payload) not in proposed:
            waiting = to_wait(record, entry)
            if waiting is not None:
                yield waiting


def to_wait(record: Record, entry: Entry[EvalAnswerPayload]) -> Waiting | None:
    answer = entry.payload
    question_set = record.question_set(answer.question_set_version)
    question = next(
        (
            q
            for q in (question_set.payload.questions if question_set else [])
            if q.number == answer.question
        ),
        None,
    )
    if question is None or entry.competency is None:
        return None
    first = _first_answer(record, answer) if answer.follow_up else None
    return Waiting(
        record.student,
        entry.competency,
        answer.sent_at,
        ToPropose(
            key=key_of(record.student, answer),
            question=question,
            asked=_asked(record, question, answer, first),
            answer=answer.text,
            dont_know=answer.dont_know,
            link=answer.link,
            link_content=None,
            defocus=tuple(answer.defocus),
            first_answer=None if first is None else first.text,
        ),
    )


def _first_answer(
    record: Record, answer: EvalAnswerPayload
) -> EvalAnswerPayload | None:
    return next(
        (
            a.payload
            for a in record.all(EvalAnswerPayload)
            if a.payload.question_set_version == answer.question_set_version
            and a.payload.question == answer.question
            and not a.payload.follow_up
        ),
        None,
    )


def _asked(
    record: Record,
    question: EvalQuestionPayload,
    answer: EvalAnswerPayload,
    first: EvalAnswerPayload | None,
) -> str:
    if not answer.follow_up:
        return question.wording
    shown = None if first is None else follow_up(question, first, record)
    if shown is not None:
        return shown.wording
    return question.follow_up_fallback or question.follow_up or question.wording


def proposal(
    waiting: Waiting,
    proposed: ProposedAnswer,
    summary: str,
    scale: Scale,
    thresholds: Thresholds,
) -> ProposalPayload | None:
    question = waiting.item.question
    if question.type.takes_a_verdict:
        if proposed.verdict is None or proposed.level is not None:
            return None
        strong = proposed.verdict == Verdict.YES
    else:
        if proposed.level is None or not scale.holds(proposed.level):
            return None
        strong = proposed.level == scale.top.id
    quote = _found_word_for_word(proposed.quote, waiting.item.answer)
    defocus = sum(d.seconds for d in waiting.item.defocus)
    key = waiting.item.key
    return ProposalPayload(
        question_set_version=key.question_set_version,
        question=key.question,
        follow_up=key.follow_up,
        by="AI",
        point=question.point,
        level=None if question.type.takes_a_verdict else proposed.level,
        verdict=proposed.verdict if question.type.takes_a_verdict else None,
        quote=quote,
        quote_dropped=quote is None,
        borderline=proposed.certainty < thresholds.borderline_below,
        strong_after_defocus=strong and defocus > thresholds.long_defocus_seconds,
        link_read=proposed.link_read and waiting.item.link_content is not None,
        summary=summary,
    )


def _found_word_for_word(quote: str | None, answer: str) -> str | None:
    if quote is None or not quote.strip() or quote not in answer:
        return None
    return quote
