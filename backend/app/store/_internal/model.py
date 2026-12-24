from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, cast

from app.roster import Repository, Student
from app.store._internal.copied_readings import (
    CopiedReadingPayload,
    StoredCopiedReading,
)
from app.store._internal.payloads import (
    AnswerPayload,
    CanDoPayload,
    CheckPointsPayload,
    DeclarationPayload,
    DeskNotePayload,
    DrawingPayload,
    EvalAnswerPayload,
    EvalQuestionPayload,
    EvidencePanelSnapshotPayload,
    EvidencePlanPayload,
    EvidenceRecordPayload,
    FrozenReadingPayload,
    Host,
    Kind,
    OnAnEvalQuestion,
    Payload,
    ProposalPayload,
    QuestionPayload,
    QuestionSetPayload,
    SelfAssessmentPayload,
    SoloSessionPayload,
    Standing,
    WithdrawalPayload,
)

EVERY_COMPETENCY = None


@dataclass(frozen=True)
class Entry[P: Payload]:
    competency: str | None
    step_or_drawing: str | None
    payload: P
    version: int
    at: datetime

    @property
    def kind(self) -> Kind:
        return self.payload.KIND

    @property
    def series(self) -> tuple[Kind, str | None, str | None]:
        return (self.kind, self.competency, self.step_or_drawing)


@dataclass(frozen=True)
class StoredDeclaration:
    url: str
    what_to_read: str
    repository_path: Repository | None
    host: Host
    access_when_declared: str
    at: datetime
    competency: str | None

    @property
    def for_every_competency(self) -> bool:
        return self.competency is EVERY_COMPETENCY

    @classmethod
    def from_payload(
        cls, payload: DeclarationPayload, at: datetime, competency: str | None
    ) -> StoredDeclaration:
        return cls(
            url=payload.url,
            what_to_read=payload.what_to_read,
            repository_path=payload.repository_path,
            host=payload.host,
            access_when_declared=payload.access_when_declared,
            at=at,
            competency=competency,
        )


@dataclass(frozen=True)
class DrawingFiles:
    png: bytes
    snapshot: dict[str, Any]


DRAWINGS_FOLDER = "drawings"


def drawing_paths(student: Student, competency: str, drawing: str) -> tuple[str, str]:
    base = f"{DRAWINGS_FOLDER}/{student.github_login}/{competency}/{drawing}"
    return f"{base}.png", f"{base}.snapshot.json"


def snapshot_file(snapshot: dict[str, Any]) -> bytes:
    return json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )


def drawing_payload(
    student: Student,
    competency: str,
    drawing: str,
    png: bytes,
    snapshot: bytes,
    commit: str | None = None,
) -> DrawingPayload:
    png_path, snapshot_path = drawing_paths(student, competency, drawing)
    return DrawingPayload(
        png=png_path,
        png_bytes=len(png),
        snapshot=snapshot_path,
        snapshot_bytes=len(snapshot),
        commit=commit,
    )


FROZEN_READINGS_FOLDER = "frozen-readings"


@dataclass(frozen=True)
class ReadingToFreeze:
    repository: Repository
    data: bytes


def frozen_reading_path(student: Student, repository: Repository) -> str:
    return f"{FROZEN_READINGS_FOLDER}/{student.github_login}/{repository.lower()}.json"


@dataclass(frozen=True)
class Record:
    student: Student
    entries: tuple[Entry[Payload], ...] = ()

    def history[P: Payload](
        self,
        payload: type[P],
        competency: str | None,
        step_or_drawing: str | None = None,
    ) -> list[Entry[P]]:
        return [
            e
            for e in self.all(payload, competency)
            if (e.competency, e.step_or_drawing) == (competency, step_or_drawing)
        ]

    def latest[P: Payload](
        self,
        payload: type[P],
        competency: str | None,
        step_or_drawing: str | None = None,
    ) -> Entry[P] | None:
        versions = self.history(payload, competency, step_or_drawing)
        return versions[-1] if versions else None

    def all[P: Payload](
        self, payload: type[P], competency: str | None = None
    ) -> list[Entry[P]]:
        return [
            cast(Entry[P], e)
            for e in self.entries
            if isinstance(e.payload, payload) and competency in (None, e.competency)
        ]

    def question_set(
        self, version: int | None = None
    ) -> Entry[QuestionSetPayload] | None:
        return self._of_every_competency(QuestionSetPayload, version)

    def evidence_record(
        self, version: int | None = None
    ) -> Entry[EvidenceRecordPayload] | None:
        return self._of_every_competency(EvidenceRecordPayload, version)

    @property
    def evidence_is_frozen(self) -> bool:
        latest = self.evidence_record()
        return latest is not None and not latest.payload.nothing_to_read

    def _of_every_competency[P: Payload](
        self, payload: type[P], version: int | None
    ) -> Entry[P] | None:
        versions = self.history(payload, EVERY_COMPETENCY)
        if version is None:
            return versions[-1] if versions else None
        return next((v for v in versions if v.version == version), None)

    def declaration(self, competency: str) -> StoredDeclaration | None:
        found: dict[str | None, StoredDeclaration | None] = {}
        for entry in self.entries:
            match entry.payload:
                case DeclarationPayload():
                    found[entry.competency] = StoredDeclaration.from_payload(
                        entry.payload, entry.at, entry.competency
                    )
                case WithdrawalPayload():
                    found[entry.competency] = None
                case EvidencePlanPayload(declaration=DeclarationPayload() as declared):
                    applies_to = (
                        entry.competency
                        if entry.payload.declared_for_this_competency
                        else EVERY_COMPETENCY
                    )
                    found[applies_to] = StoredDeclaration.from_payload(
                        declared, entry.at, applies_to
                    )
        return found.get(competency) or found.get(EVERY_COMPETENCY)

    def missed_check_points(self, competency: str, drawing: str) -> list[str] | None:
        missed = None
        for entry in self.entries:
            if entry.competency != competency:
                continue
            match entry.payload:
                case CheckPointsPayload() if entry.step_or_drawing == drawing:
                    missed = entry.payload.missed
                case SelfAssessmentPayload() if (
                    drawing in entry.payload.missed_check_points
                ):
                    missed = entry.payload.missed_check_points[drawing]
        return missed


GITHUB_COMMENT_LIMIT = 65_536
LINE_CHARS = 1_000
MAX_SEND_CHARS = 63_000


def payload_json(payload: Payload) -> str:
    return json.dumps(payload.stored(), ensure_ascii=False, separators=(", ", ": "))


def check_size(payload: Payload) -> None:
    if len(payload_json(payload)) > MAX_SEND_CHARS:
        raise SendTooLarge(
            f"a send holds at most {MAX_SEND_CHARS:,} characters of JSON"
        )


class SendTooLarge(ValueError):
    pass


class NotInTheQuestionSet(ValueError):
    pass


class NotWhatItsQuestionAsks(ValueError):
    pass


def check_its_question(
    record: Record, competency: str | None, payload: Payload
) -> None:
    if not isinstance(payload, OnAnEvalQuestion):
        return
    named = record.question_set(payload.question_set_version)
    question = next(
        (
            q
            for q in (named.payload.questions if named else [])
            if q.number == payload.question
        ),
        None,
    )
    if question is None or question.competency != competency:
        raise NotInTheQuestionSet(
            f"question set version {payload.question_set_version} holds no "
            f"question {payload.question} of {competency}"
        )
    if isinstance(payload, ProposalPayload):
        _check_it_reads_its_question(payload, question)


def _check_it_reads_its_question(
    proposal: ProposalPayload, question: EvalQuestionPayload
) -> None:
    if (proposal.verdict is not None) != question.type.takes_a_verdict:
        raise NotWhatItsQuestionAsks(
            f"a {question.type} question takes "
            + ("a verdict" if question.type.takes_a_verdict else "a level of the Scale")
        )
    if proposal.point != question.point:
        raise NotWhatItsQuestionAsks(
            f"question {question.number} is on the point {question.point}"
        )


class ValidatedRecordStands(ValueError):
    pass


class NoReadingToFreeze(ValueError):
    pass


def _refuse_a_proposal_over(
    earlier: Entry[EvidenceRecordPayload], sent: EvidenceRecordPayload, login: str
) -> None:
    if (earlier.payload.standing, sent.standing) == (
        Standing.VALIDATED,
        Standing.PROPOSED,
    ):
        raise ValidatedRecordStands(
            f"{login}'s record version {earlier.version} is "
            "validated by the Instructor: a proposed record does not supersede it"
        )


def resting_on_frozen_readings(
    record: Record,
    sent: EvidenceRecordPayload,
    to_freeze: list[ReadingToFreeze],
    freeze: Callable[[dict[str, bytes]], str | None],
) -> EvidenceRecordPayload:
    earlier = record.evidence_record()
    if earlier is not None:
        _refuse_a_proposal_over(earlier, sent, record.student.github_login)
    if sent.nothing_to_read:
        return sent.model_copy(update={"readings": []})
    if earlier is not None and record.evidence_is_frozen:
        return sent.model_copy(
            update={
                "readings": earlier.payload.readings,
                "copied_readings": sent.copied_readings
                or earlier.payload.copied_readings,
            }
        )
    if not to_freeze:
        if not sent.copied_readings:
            raise NoReadingToFreeze(
                f"{record.student.github_login} has no stored reading for a first "
                "record to rest on"
            )
        return sent.model_copy(update={"readings": []})
    paths = {
        r.repository: frozen_reading_path(record.student, r.repository)
        for r in to_freeze
    }
    commit = freeze({paths[r.repository]: r.data for r in to_freeze})
    readings = [
        FrozenReadingPayload(repository=repository, path=path, commit=commit)
        for repository, path in paths.items()
    ]
    return sent.model_copy(update={"readings": readings})


class Store(Protocol):
    def open_record(self, student: Student) -> None: ...

    def record(self, student: Student) -> Record: ...

    def records(self, students: list[Student]) -> list[Record]: ...

    def read_again(self, students: list[Student]) -> list[Record]: ...

    def writes_since(self, instant: datetime) -> int: ...

    def send_answer(
        self, student: Student, competency: str, step: str, fields: dict[str, str]
    ) -> Entry[AnswerPayload]: ...

    def send_drawing(
        self,
        student: Student,
        competency: str,
        drawing: str,
        png: bytes,
        snapshot: dict[str, Any],
    ) -> Entry[DrawingPayload]: ...

    def drawing(
        self, student: Student, competency: str, drawing: str
    ) -> DrawingFiles | None: ...

    def send_missed_check_points(
        self, student: Student, competency: str, drawing: str, missed: list[str]
    ) -> Entry[CheckPointsPayload]: ...

    def send_self_assessment(
        self, student: Student, competency: str, assessment: SelfAssessmentPayload
    ) -> Entry[SelfAssessmentPayload]: ...

    def send_evidence_plan(
        self, student: Student, competency: str, plan: EvidencePlanPayload
    ) -> Entry[EvidencePlanPayload]: ...

    def send_declaration(
        self,
        student: Student,
        competency: str | None,
        declaration: DeclarationPayload,
    ) -> Entry[DeclarationPayload]: ...

    def withdraw_declaration(
        self, student: Student, competency: str | None
    ) -> Entry[WithdrawalPayload]: ...

    def send_question(
        self, student: Student, competency: str, step: str, text: str
    ) -> Entry[QuestionPayload]: ...

    def send_evidence_panel_snapshot(
        self, student: Student, competency: str, snapshot: dict[str, Any]
    ) -> Entry[EvidencePanelSnapshotPayload]: ...

    def send_question_set(
        self, student: Student, question_set: QuestionSetPayload
    ) -> Entry[QuestionSetPayload]: ...

    def send_eval_answer(
        self, student: Student, competency: str, answer: EvalAnswerPayload
    ) -> Entry[EvalAnswerPayload]: ...

    def send_proposal(
        self, student: Student, competency: str, proposal: ProposalPayload
    ) -> Entry[ProposalPayload]: ...

    def send_desk_note(
        self, student: Student, competency: str, note: DeskNotePayload
    ) -> Entry[DeskNotePayload]: ...

    def send_solo_session(
        self, student: Student, session: SoloSessionPayload
    ) -> Entry[SoloSessionPayload]: ...

    def send_can_do(
        self, student: Student, competency: str, can_do: CanDoPayload
    ) -> Entry[CanDoPayload]: ...

    def send_evidence_record(
        self,
        student: Student,
        record: EvidenceRecordPayload,
        to_freeze: list[ReadingToFreeze],
    ) -> Entry[EvidenceRecordPayload]: ...

    def frozen_reading(self, frozen: FrozenReadingPayload) -> bytes | None: ...

    def send_copied_reading(
        self, student: Student, reading: CopiedReadingPayload
    ) -> StoredCopiedReading: ...

    def copied_reading(self, path: str) -> StoredCopiedReading | None: ...

    def copied_readings(self, student: Student) -> list[StoredCopiedReading]: ...
