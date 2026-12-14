from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from typing import NamedTuple

from pydantic import BaseModel

from app.closing import Scale
from app.eval_path import Progress, Screen
from app.roster import Student
from app.store import (
    CompetencyBandPayload,
    DeskNotePayload,
    Entry,
    EvalAnswerPayload,
    EvalQuestionPayload,
    EvidenceRecordPayload,
    ProposalPayload,
    QuestionType,
    Record,
    Standing,
    Verdict,
)


class Stage(StrEnum):
    NOT_STARTED = "not-started"
    ANSWERING = "answering"
    WAITING_FOR_THE_BREAK = "waiting-for-the-break"
    FINISHED = "finished"
    NO_QUESTION_SET = "no-question-set"


class AgainstReadingDay(StrEnum):
    ABOVE = "above"
    SAME = "same"
    BELOW = "below"


class CurrentQuestionOut(BaseModel):
    number: int
    total: int
    competency: str
    seconds_spent: int
    budget_minutes: int


class PointOut(BaseModel):
    question: int
    competency: str
    point: str | None
    type: QuestionType
    pending: bool
    level: str | None = None
    verdict: Verdict | None = None
    reading_day_level: str | None = None
    against_reading_day: AgainstReadingDay | None = None
    follow_up_pending: bool = False
    borderline: bool = False
    strong_after_defocus: bool = False


class RowOut(BaseModel):
    name: str
    github_id: int
    github_login: str
    stage: Stage
    at_the_desk: bool
    current: CurrentQuestionOut | None = None
    defocus_seconds: int = 0
    record: Standing | None = None
    points: list[PointOut] = []


_STAGES = {
    Screen.RULES: Stage.NOT_STARTED,
    Screen.SAMPLE: Stage.NOT_STARTED,
    Screen.QUESTION: Stage.ANSWERING,
    Screen.BREAK_NEXT: Stage.WAITING_FOR_THE_BREAK,
    Screen.CHANGED_CONSTRAINT_OR_FINISH: Stage.ANSWERING,
    Screen.END: Stage.FINISHED,
    Screen.NO_QUESTION_SET: Stage.NO_QUESTION_SET,
}


def not_started(student: Student, at_the_desk: bool) -> RowOut:
    return RowOut(
        name=student.name,
        github_id=student.github_id,
        github_login=student.github_login,
        stage=Stage.NOT_STARTED,
        at_the_desk=at_the_desk,
    )


def row(
    record: Record,
    progress: Progress,
    scale: Scale,
    minutes: dict[str, int],
    at_the_desk: bool,
) -> RowOut:
    student = record.student
    version = progress.version
    question_set = None if version is None else record.question_set(version)
    if version is None or question_set is None:
        return RowOut(
            name=student.name,
            github_id=student.github_id,
            github_login=student.github_login,
            stage=Stage.NO_QUESTION_SET,
            at_the_desk=at_the_desk,
        )
    answers = on_the_set(record, EvalAnswerPayload, version)
    proposals = on_the_set(record, ProposalPayload, version)
    evidence = record.evidence_record()
    reading = Reading(None if evidence is None else evidence.payload, scale)
    current = progress.current
    stage = _STAGES[progress.screen] if progress.started else Stage.NOT_STARTED
    return RowOut(
        name=student.name,
        github_id=student.github_id,
        github_login=student.github_login,
        stage=stage,
        at_the_desk=at_the_desk,
        current=None
        if current is None or stage != Stage.ANSWERING
        else CurrentQuestionOut(
            number=current.number,
            total=current.total,
            competency=current.question.competency,
            seconds_spent=progress.seconds_spent,
            budget_minutes=minutes[current.question.competency],
        ),
        defocus_seconds=progress.current_defocus_seconds
        + sum(d.seconds for a in answers for d in a.payload.defocus),
        record=None if evidence is None else evidence.payload.standing,
        points=[
            point_of(question, answers, proposals, reading)
            for question in question_set.payload.questions
            if any(
                a.payload.question == question.number and not a.payload.follow_up
                for a in answers
            )
        ],
    )


def on_the_set[P: (EvalAnswerPayload, ProposalPayload, DeskNotePayload)](
    record: Record, payload: type[P], version: int
) -> list[Entry[P]]:
    return [e for e in record.all(payload) if e.payload.question_set_version == version]


class Reading:
    def __init__(self, record: EvidenceRecordPayload | None, scale: Scale) -> None:
        self._competencies: dict[str, CompetencyBandPayload] = (
            {} if record is None else {c.competency: c for c in record.competencies}
        )
        self._scale = scale

    def label(self, level: str) -> str:
        return self._scale.label(level)

    def level_of(self, question: EvalQuestionPayload) -> str | None:
        competency = self._competencies.get(question.competency)
        if competency is None or question.point is None:
            return None
        return next(
            (p.level for p in competency.points if p.point == question.point), None
        )

    def against(self, proposed: str, reading_day: str) -> AgainstReadingDay | None:
        difference = self._scale.compare(proposed, reading_day)
        if difference is None:
            return None
        if difference > 0:
            return AgainstReadingDay.ABOVE
        if difference < 0:
            return AgainstReadingDay.BELOW
        return AgainstReadingDay.SAME


def _latest(
    proposals: Sequence[Entry[ProposalPayload]], question: int, follow_up: bool
) -> ProposalPayload | None:
    found = [
        p.payload
        for p in proposals
        if p.payload.question == question and p.payload.follow_up == follow_up
    ]
    return found[-1] if found else None


class Deciding(NamedTuple):
    proposal: ProposalPayload | None
    follow_up_pending: bool


def deciding(
    question: EvalQuestionPayload,
    answers: Sequence[Entry[EvalAnswerPayload]],
    proposals: Sequence[Entry[ProposalPayload]],
) -> Deciding:
    followed_up = any(
        a.payload.question == question.number and a.payload.follow_up for a in answers
    )
    after_follow_up = _latest(proposals, question.number, follow_up=True)
    return Deciding(
        (followed_up and after_follow_up)
        or _latest(proposals, question.number, follow_up=False),
        followed_up and after_follow_up is None,
    )


def point_of(
    question: EvalQuestionPayload,
    answers: Sequence[Entry[EvalAnswerPayload]],
    proposals: Sequence[Entry[ProposalPayload]],
    reading: Reading,
) -> PointOut:
    proposal, follow_up_pending = deciding(question, answers, proposals)
    reading_day = None if question.type.takes_a_verdict else reading.level_of(question)
    point = PointOut(
        question=question.number,
        competency=question.competency,
        point=question.point,
        type=question.type,
        pending=proposal is None,
        reading_day_level=None if reading_day is None else reading.label(reading_day),
        follow_up_pending=follow_up_pending,
    )
    if proposal is None:
        return point
    level = proposal.level
    if level is None:
        return point.model_copy(
            update={
                "verdict": proposal.verdict,
                "borderline": proposal.borderline,
                "strong_after_defocus": proposal.strong_after_defocus,
            }
        )
    return point.model_copy(
        update={
            "level": reading.label(level),
            "against_reading_day": None
            if reading_day is None
            else reading.against(level, reading_day),
            "borderline": proposal.borderline,
            "strong_after_defocus": proposal.strong_after_defocus,
        }
    )
