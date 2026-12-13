from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol

from pydantic import ValidationError

from app.course import COMPETENCIES
from app.roster import Student
from app.store import QuestionSetPayload, Store

WRITES_PER_ENTRY = 2


class Refused(ValueError):
    pass


class PostedKind[P](Protocol):
    def writes(self, entry: P) -> int: ...

    def parse(self, text: str, student: Student) -> P: ...

    def send(self, store: Store, student: Student, entry: P) -> str: ...

    def would_write(self, entry: P) -> str: ...

    def describe(self, student: Student, entry: P) -> str: ...


@dataclass(frozen=True)
class QuestionSets:
    def writes(self, entry: QuestionSetPayload) -> int:
        return WRITES_PER_ENTRY

    def parse(self, text: str, student: Student) -> QuestionSetPayload:
        try:
            question_set = QuestionSetPayload.model_validate(json.loads(text))
        except (json.JSONDecodeError, ValidationError) as error:
            raise Refused(f"not a question set: {error}") from error
        numbers = [q.number for q in question_set.questions]
        if not numbers:
            raise Refused("not a question set: it holds no question")
        if len(set(numbers)) != len(numbers):
            raise Refused("not a question set: two questions share a number")
        unknown = sorted(
            {q.competency for q in question_set.questions} - set(COMPETENCIES)
        )
        if unknown:
            raise Refused(f"not a question set: {', '.join(unknown)} is no Competency")
        return question_set

    def send(self, store: Store, student: Student, entry: QuestionSetPayload) -> str:
        written = store.send_question_set(student, entry)
        return f"question set version {written.version}"

    def would_write(self, entry: QuestionSetPayload) -> str:
        return "a question set"

    def describe(self, student: Student, entry: QuestionSetPayload) -> str:
        return f"{len(entry.questions)} questions"


QUESTION_SETS = QuestionSets()
