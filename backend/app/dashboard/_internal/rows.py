from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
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
    point: str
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
    solo_session: bool = False
    current: CurrentQuestionOut | None = None
    defocus_seconds: int = 0
    record: Standing | None = None
    points: list[PointOut] = []


_STAGES = {
    Screen.RULES: Stage.NOT_STARTED,
    Screen.SAMPLE: Stage.NOT_STARTED,
    Screen.QUESTION: Stage.ANSWERING,
    Screen.BREAK_NEXT: Stage.WAITING_FOR_THE_BREAK,
    Screen.BREAK_OFFERED: Stage.ANSWERING,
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
    on_the_set = OnTheSet.of(record, progress.version, scale)
    if on_the_set is None:
        return RowOut(
            name=student.name,
            github_id=student.github_id,
            github_login=student.github_login,
            stage=Stage.NO_QUESTION_SET,
            at_the_desk=at_the_desk,
        )
    answers = on_the_set.answers
    evidence = record.evidence_record()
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
        points=[on_the_set.point_of(question) for question, _ in on_the_set.answered],
    )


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
        if competency is None:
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


@dataclass(frozen=True)
class OnTheSet:
    questions: Sequence[EvalQuestionPayload]
    answers: Sequence[Entry[EvalAnswerPayload]]
    proposals: Sequence[Entry[ProposalPayload]]
    notes: Sequence[Entry[DeskNotePayload]]
    reading: Reading

    @classmethod
    def of(cls, record: Record, version: int | None, scale: Scale) -> OnTheSet | None:
        question_set = None if version is None else record.question_set(version)
        if version is None or question_set is None:
            return None
        evidence = record.evidence_record()
        return cls(
            question_set.payload.questions,
            _on(version, record.all(EvalAnswerPayload)),
            _on(version, record.all(ProposalPayload)),
            _on(version, record.all(DeskNotePayload)),
            Reading(None if evidence is None else evidence.payload, scale),
        )

    @property
    def answered(self) -> list[tuple[EvalQuestionPayload, EvalAnswerPayload]]:
        return [
            (question, first.payload)
            for question in self.questions
            if (first := self.answer(question.number, follow_up=False)) is not None
        ]

    def answer(self, question: int, follow_up: bool) -> Entry[EvalAnswerPayload] | None:
        found = _about(self.answers, question, follow_up)
        return found[0] if found else None

    def proposal(self, question: int, follow_up: bool) -> ProposalPayload | None:
        found = _about(self.proposals, question, follow_up)
        return found[-1].payload if found else None

    def notes_on(self, question: int, follow_up: bool) -> list[Entry[DeskNotePayload]]:
        return _about(self.notes, question, follow_up)

    def deciding(self, question: int) -> Deciding:
        followed_up = self.answer(question, follow_up=True) is not None
        after_follow_up = self.proposal(question, follow_up=True)
        return Deciding(
            (followed_up and after_follow_up)
            or self.proposal(question, follow_up=False),
            followed_up and after_follow_up is None,
        )

    def settled_at_the_desk(self, question: int) -> bool:
        proposal = self.deciding(question).proposal
        read_the_follow_up = proposal is not None and proposal.follow_up
        return bool(
            self.notes_on(question, follow_up=True)
            or (not read_the_follow_up and self.notes_on(question, follow_up=False))
        )

    def point_of(self, question: EvalQuestionPayload) -> PointOut:
        return _point_of(question, self.deciding(question.number), self.reading)


class Deciding(NamedTuple):
    proposal: ProposalPayload | None
    follow_up_pending: bool


def _on[P: (EvalAnswerPayload, ProposalPayload, DeskNotePayload)](
    version: int, entries: Sequence[Entry[P]]
) -> list[Entry[P]]:
    return [e for e in entries if e.payload.question_set_version == version]


def _about[P: (EvalAnswerPayload, ProposalPayload, DeskNotePayload)](
    entries: Sequence[Entry[P]], question: int, follow_up: bool
) -> list[Entry[P]]:
    return [
        e
        for e in entries
        if e.payload.question == question and e.payload.follow_up == follow_up
    ]


def _point_of(
    question: EvalQuestionPayload, deciding: Deciding, reading: Reading
) -> PointOut:
    proposal, follow_up_pending = deciding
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
