from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.roster import Student
from app.store._internal.copied_readings import (
    CopiedReadingPayload,
    CopiedReadings,
    StoredCopiedReading,
)
from app.store._internal.model import (
    EVERY_COMPETENCY,
    MAX_SEND_CHARS,
    DrawingFiles,
    Entry,
    NoReadingToFreeze,
    NotInTheQuestionSet,
    NotWhatItsQuestionAsks,
    ReadingToFreeze,
    Record,
    SendTooLarge,
    Store,
    StoredDeclaration,
    ValidatedRecordStands,
    check_its_question,
    check_size,
    drawing_paths,
    drawing_payload,
    resting_on_frozen_readings,
    snapshot_file,
)
from app.store._internal.payloads import (
    GITHUB,
    GITLAB,
    OTHER,
    AnswerPayload,
    CanDoPayload,
    CheckPointsPayload,
    CompetencyBandPayload,
    DeclarationPayload,
    DefocusPayload,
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
    Payload,
    PointLevelPayload,
    ProposalPayload,
    ProvisionalBand,
    QuestionPayload,
    QuestionSetPayload,
    QuestionType,
    ReadingDayLevelPayload,
    SelfAssessmentPayload,
    SoloSessionPayload,
    Standing,
    Verdict,
    Verification,
    WithdrawalPayload,
)
from app.store._internal.unavailable import StoreUnavailable
from app.store.github import GitHubStore

__all__ = [
    "EVERY_COMPETENCY",
    "GITHUB",
    "GITLAB",
    "MAX_SEND_CHARS",
    "OTHER",
    "AnswerPayload",
    "CanDoPayload",
    "CompetencyBandPayload",
    "CopiedReadingPayload",
    "DeclarationPayload",
    "DefocusPayload",
    "DeskNotePayload",
    "DrawingFiles",
    "DrawingPayload",
    "Entry",
    "EvalAnswerPayload",
    "EvalQuestionPayload",
    "EvidencePlanPayload",
    "EvidenceRecordPayload",
    "FrozenReadingPayload",
    "GitHubStore",
    "Host",
    "InMemoryStore",
    "Kind",
    "NoReadingToFreeze",
    "NotInTheQuestionSet",
    "NotWhatItsQuestionAsks",
    "Payload",
    "PointLevelPayload",
    "ProposalPayload",
    "ProvisionalBand",
    "QuestionPayload",
    "QuestionSetPayload",
    "QuestionType",
    "ReadingDayLevelPayload",
    "ReadingToFreeze",
    "Record",
    "SelfAssessmentPayload",
    "SendTooLarge",
    "SoloSessionPayload",
    "Store",
    "StoreUnavailable",
    "Standing",
    "StoredCopiedReading",
    "StoredDeclaration",
    "ValidatedRecordStands",
    "Verdict",
    "Verification",
    "WithdrawalPayload",
    "drawing_paths",
]


def _now() -> datetime:
    return datetime.now(UTC)


class _FilesInMemory:
    def __init__(self) -> None:
        self._files: dict[str, bytes] = {}

    def names(self, folder: str) -> list[str]:
        return [
            path.removeprefix(f"{folder}/")
            for path in list(self._files)
            if path.startswith(f"{folder}/")
        ]

    def read_if_there(self, path: str) -> bytes | None:
        return self._files.get(path)

    def create(self, path: str, data: bytes, message: str) -> bool:
        return self._files.setdefault(path, data) is data


@dataclass
class InMemoryStore:
    clock: Callable[[], datetime] = _now
    writes: int = 0
    _entries: dict[int, list[Entry[Payload]]] = field(default_factory=dict)
    _drawings: dict[tuple[int, str, str], DrawingFiles] = field(default_factory=dict)
    _frozen: dict[str, bytes] = field(default_factory=dict)
    _copied_readings: CopiedReadings = field(
        default_factory=lambda: CopiedReadings(_FilesInMemory(), time.sleep)
    )
    _written_at: list[datetime] = field(default_factory=list)
    _lock: threading.RLock = field(default_factory=threading.RLock)

    def open_record(self, student: Student) -> None:
        pass

    def record(self, student: Student) -> Record:
        with self._lock:
            return Record(student, tuple(self._entries.get(student.github_id, ())))

    def records(self, students: list[Student]) -> list[Record]:
        return [self.record(student) for student in students]

    def read_again(self, students: list[Student]) -> list[Record]:
        return self.records(students)

    def writes_since(self, instant: datetime) -> int:
        with self._lock:
            return sum(1 for at in self._written_at if at > instant)

    def _append[P: Payload](
        self,
        student: Student,
        competency: str | None,
        step_or_drawing: str | None,
        payload: P,
    ) -> Entry[P]:
        check_size(payload)
        with self._lock:
            entries = self._entries.setdefault(student.github_id, [])
            check_its_question(Record(student, tuple(entries)), competency, payload)
            version = 1 + sum(
                1
                for e in entries
                if e.series == (payload.KIND, competency, step_or_drawing)
            )
            entry = Entry(competency, step_or_drawing, payload, version, self.clock())
            entries.append(entry)
            self.writes += 1
            self._written_at.append(entry.at)
            return entry

    def send_answer(
        self, student: Student, competency: str, step: str, fields: dict[str, str]
    ) -> Entry[AnswerPayload]:
        return self._append(student, competency, step, AnswerPayload(fields=fields))

    def send_drawing(
        self,
        student: Student,
        competency: str,
        drawing: str,
        png: bytes,
        snapshot: dict[str, Any],
    ) -> Entry[DrawingPayload]:
        payload = drawing_payload(
            student, competency, drawing, png, snapshot_file(snapshot)
        )
        check_size(payload)
        with self._lock:
            self._drawings[(student.github_id, competency, drawing)] = DrawingFiles(
                png, snapshot
            )
        return self._append(student, competency, drawing, payload)

    def drawing(
        self, student: Student, competency: str, drawing: str
    ) -> DrawingFiles | None:
        with self._lock:
            return self._drawings.get((student.github_id, competency, drawing))

    def send_missed_check_points(
        self, student: Student, competency: str, drawing: str, missed: list[str]
    ) -> Entry[CheckPointsPayload]:
        return self._append(
            student, competency, drawing, CheckPointsPayload(missed=missed)
        )

    def send_self_assessment(
        self, student: Student, competency: str, assessment: SelfAssessmentPayload
    ) -> Entry[SelfAssessmentPayload]:
        return self._append(student, competency, None, assessment)

    def send_evidence_plan(
        self, student: Student, competency: str, plan: EvidencePlanPayload
    ) -> Entry[EvidencePlanPayload]:
        return self._append(student, competency, None, plan)

    def send_declaration(
        self,
        student: Student,
        competency: str | None,
        declaration: DeclarationPayload,
    ) -> Entry[DeclarationPayload]:
        return self._append(student, competency, None, declaration)

    def withdraw_declaration(
        self, student: Student, competency: str | None
    ) -> Entry[WithdrawalPayload]:
        return self._append(student, competency, None, WithdrawalPayload())

    def send_question(
        self, student: Student, competency: str, step: str, text: str
    ) -> Entry[QuestionPayload]:
        return self._append(student, competency, step, QuestionPayload(text=text))

    def send_evidence_panel_snapshot(
        self, student: Student, competency: str, snapshot: dict[str, Any]
    ) -> Entry[EvidencePanelSnapshotPayload]:
        return self._append(
            student,
            competency,
            None,
            EvidencePanelSnapshotPayload.model_validate(snapshot),
        )

    def send_question_set(
        self, student: Student, question_set: QuestionSetPayload
    ) -> Entry[QuestionSetPayload]:
        return self._append(student, EVERY_COMPETENCY, None, question_set)

    def send_eval_answer(
        self, student: Student, competency: str, answer: EvalAnswerPayload
    ) -> Entry[EvalAnswerPayload]:
        return self._append(student, competency, None, answer)

    def send_proposal(
        self, student: Student, competency: str, proposal: ProposalPayload
    ) -> Entry[ProposalPayload]:
        return self._append(student, competency, None, proposal)

    def send_desk_note(
        self, student: Student, competency: str, note: DeskNotePayload
    ) -> Entry[DeskNotePayload]:
        return self._append(student, competency, None, note)

    def send_solo_session(
        self, student: Student, session: SoloSessionPayload
    ) -> Entry[SoloSessionPayload]:
        return self._append(student, EVERY_COMPETENCY, None, session)

    def send_can_do(
        self, student: Student, competency: str, can_do: CanDoPayload
    ) -> Entry[CanDoPayload]:
        return self._append(student, competency, None, can_do)

    def send_evidence_record(
        self,
        student: Student,
        record: EvidenceRecordPayload,
        to_freeze: list[ReadingToFreeze],
    ) -> Entry[EvidenceRecordPayload]:
        check_size(record)
        with self._lock:
            to_append = resting_on_frozen_readings(
                self.record(student), record, to_freeze, self._freeze
            )
            return self._append(student, EVERY_COMPETENCY, None, to_append)

    def _freeze(self, files: dict[str, bytes]) -> None:
        self._frozen.update(files)

    def frozen_reading(self, frozen: FrozenReadingPayload) -> bytes | None:
        with self._lock:
            return self._frozen.get(frozen.path)

    def send_copied_reading(
        self, student: Student, reading: CopiedReadingPayload
    ) -> StoredCopiedReading:
        return self._copied_readings.send(student, reading)

    def copied_reading(self, path: str) -> StoredCopiedReading | None:
        return self._copied_readings.at(path)

    def copied_readings(self, student: Student) -> list[StoredCopiedReading]:
        return self._copied_readings.current(student)
