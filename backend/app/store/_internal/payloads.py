from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, ClassVar, Literal

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from app.roster import Repository


class Kind(StrEnum):
    ANSWER = "answer"
    DRAWING = "drawing"
    CHECK_POINTS = "check-points"
    SELF_ASSESSMENT = "self-assessment"
    EVIDENCE_PLAN = "evidence-plan"
    DECLARATION = "declaration"
    QUESTION = "question"
    EVIDENCE_PANEL_SNAPSHOT = "evidence-panel-snapshot"
    QUESTION_SET = "question-set"
    EVAL_ANSWER = "eval-answer"
    PROPOSAL = "proposal"
    DESK_NOTE = "desk-note"
    EVIDENCE_RECORD = "evidence-record"
    SOLO_SESSION = "solo-session"
    CAN_DO = "can-do"


Host = Literal["github", "gitlab", "other"]
GITHUB: Host = "github"
GITLAB: Host = "gitlab"
OTHER: Host = "other"


class Payload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    KIND: ClassVar[Kind]

    def stored(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_defaults=True)


class AnswerPayload(Payload):
    KIND = Kind.ANSWER
    fields: dict[str, str]


class DrawingPayload(Payload):
    KIND = Kind.DRAWING
    png: str
    png_bytes: int
    snapshot: str
    snapshot_bytes: int
    commit: str | None = None


class CheckPointsPayload(Payload):
    KIND = Kind.CHECK_POINTS
    missed: list[str]


class PointLevelPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    level: str
    link: str | None


class SelfAssessmentPayload(Payload):
    KIND = Kind.SELF_ASSESSMENT
    levels: dict[str, PointLevelPayload]
    missed_check_points: dict[str, list[str]] = Field(default_factory=dict)


class DeclarationPayload(Payload):
    KIND = Kind.DECLARATION
    url: str
    what_to_read: str = Field(validation_alias=AliasChoices("what_to_read", "note"))
    repository_path: Repository | None = Field(
        default=None, validation_alias=AliasChoices("repository_path", "repository")
    )
    host: Host
    access_when_declared: str = Field(
        validation_alias=AliasChoices("access_when_declared", "access")
    )

    @model_validator(mode="after")
    def _a_repository_or_another_link(self) -> DeclarationPayload:
        if (self.host == OTHER) != (self.repository_path is None):
            raise ValueError("a repository has its path, and another link has none")
        return self


class WithdrawalPayload(Payload):
    KIND = Kind.DECLARATION


class EvidencePlanPayload(Payload):
    KIND = Kind.EVIDENCE_PLAN
    text: str
    example: str | None = None
    confirmed: bool = False
    drafted: bool = False
    declaration: DeclarationPayload | None = None
    declared_for_this_competency: bool = False
    evidence_panel_snapshot: dict[str, Any] | None = None


class QuestionPayload(Payload):
    KIND = Kind.QUESTION
    text: str


class EvidencePanelSnapshotPayload(Payload):
    model_config = ConfigDict(frozen=True, extra="allow")
    KIND = Kind.EVIDENCE_PANEL_SNAPSHOT


class QuestionType(StrEnum):
    SHOW = "show"
    APPLY = "apply"
    COURSE_MATERIAL = "course-material"
    COMMON = "common"
    JUSTIFICATION = "justification"

    @property
    def takes_a_verdict(self) -> bool:
        return self == QuestionType.JUSTIFICATION

    @property
    def calls_for_a_link(self) -> bool:
        return self in (QuestionType.SHOW, QuestionType.APPLY)


class EvalQuestionPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    number: int
    competency: str
    point: str
    reading_day_level: str | None = None
    type: QuestionType
    section: str | None = None
    wording: str
    expectation: dict[str, str]
    follow_up: str | None = None
    follow_up_fallback: str | None = None
    follow_up_link: str | None = None


class QuestionSetPayload(Payload):
    KIND = Kind.QUESTION_SET
    questions: list[EvalQuestionPayload]


class OnAnEvalQuestion(Payload):
    question_set_version: int
    question: int


class OnAnEvalAnswer(OnAnEvalQuestion):
    follow_up: bool = False


class DefocusPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    seconds: int
    reason: str = ""


class EvalAnswerPayload(OnAnEvalAnswer):
    KIND = Kind.EVAL_ANSWER
    text: str = ""
    link: str | None = None
    dont_know: bool = False
    defocus: list[DefocusPayload] = Field(default_factory=list)
    shown_at: datetime
    sent_at: datetime

    @model_validator(mode="after")
    def _an_answer_or_i_dont_know(self) -> EvalAnswerPayload:
        if self.dont_know and (self.text or self.link is not None):
            raise ValueError('"I don\'t know" holds no text and no link')
        if not self.dont_know and not self.text.strip():
            raise ValueError('an answer holds a text, or says "I don\'t know"')
        return self


class Verdict(StrEnum):
    YES = "yes"
    NOT_YET = "not-yet"


type ByAI = Literal["AI"]


class ProposalPayload(OnAnEvalAnswer):
    KIND = Kind.PROPOSAL
    by: ByAI
    point: str
    level: str | None = None
    verdict: Verdict | None = None
    quote: str | None = None
    quote_dropped: bool = False
    borderline: bool = False
    strong_after_defocus: bool = False
    link_read: bool = False
    summary: str

    @model_validator(mode="after")
    def _a_level_or_a_verdict(self) -> ProposalPayload:
        if (self.level is None) == (self.verdict is None):
            raise ValueError("a proposal holds a level of the Scale or a verdict")
        if self.quote_dropped == (self.quote is not None):
            raise ValueError("a proposal holds a quote or says it was dropped")
        return self


class DeskNotePayload(OnAnEvalAnswer):
    KIND = Kind.DESK_NOTE
    asked: str
    settled_by: str


class CanDoPayload(OnAnEvalQuestion):
    KIND = Kind.CAN_DO
    i_can: str = Field(pattern=r"\S")


class SoloSessionPayload(Payload):
    KIND = Kind.SOLO_SESSION
    allowed_at: datetime
    started_at: datetime | None = None
    question_set_version: int | None = None
    break_started_at: datetime | None = None
    break_ended_at: datetime | None = None


class Verification(StrEnum):
    PROVEN = "proven"
    DECLARED_NOT_VERIFIED = "declared, not verified"


class Standing(StrEnum):
    PROPOSED = "proposed"
    VALIDATED = "validated"


class ProvisionalBand(StrEnum):
    RESIT_NOT_EVALUABLE = "Resit/Not Evaluable"
    NEEDS_WORK = "Needs Work"
    BASIC = "Basic"
    SOLID_TO_BE_JUSTIFIED = "Solid, to be justified"
    SOLID = "Solid"
    OUTSTANDING = "Outstanding"


class ReadingDayLevelPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    point: str
    level: str
    reason: str = Field(pattern=r"\S")
    verification: Verification


class CompetencyBandPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    competency: str
    points: list[ReadingDayLevelPayload]
    provisional_band: ProvisionalBand


class FrozenReadingPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    repository: Repository
    path: str
    commit: str | None = None


class EvidenceRecordPayload(Payload):
    KIND = Kind.EVIDENCE_RECORD
    standing: Standing
    nothing_to_read: bool = False
    competencies: list[CompetencyBandPayload] = Field(default_factory=list)
    readings: list[FrozenReadingPayload] = Field(default_factory=list)
    copied_readings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _nothing_to_read_stands_alone(self) -> EvidenceRecordPayload:
        if self.nothing_to_read and (self.competencies or self.copied_readings):
            raise ValueError(
                "a record with nothing to read holds no Competency and no reading"
            )
        return self


_PAYLOADS: dict[Kind, type[Payload]] = {
    model.KIND: model
    for model in (
        AnswerPayload,
        DrawingPayload,
        CheckPointsPayload,
        SelfAssessmentPayload,
        EvidencePlanPayload,
        DeclarationPayload,
        QuestionPayload,
        EvidencePanelSnapshotPayload,
        QuestionSetPayload,
        EvalAnswerPayload,
        ProposalPayload,
        DeskNotePayload,
        EvidenceRecordPayload,
        SoloSessionPayload,
        CanDoPayload,
    )
}


class UnreadablePayload(ValueError):
    pass


def read_payload(kind: Kind, stored: dict[str, Any]) -> Payload:
    if kind == Kind.DECLARATION and not stored:
        return WithdrawalPayload()
    try:
        return _PAYLOADS[kind].model_validate(stored)
    except ValidationError as error:
        raise UnreadablePayload(f"a {kind} entry: {error}") from error
