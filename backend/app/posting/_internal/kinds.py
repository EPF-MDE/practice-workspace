from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol

from pydantic import ValidationError

from app.course import COMPETENCIES
from app.roster import Student
from app.store import Entry, Payload, QuestionSetPayload, Store


class NotAnEntry(ValueError):
    pass


class EntryKind[P: Payload](Protocol):
    @property
    def name(self) -> str: ...

    def parse(self, text: str) -> P: ...

    def send(self, store: Store, student: Student, entry: P) -> Entry[P]: ...

    def describe(self, entry: P) -> str: ...


@dataclass(frozen=True)
class QuestionSets:
    name: str = "question set"

    def parse(self, text: str) -> QuestionSetPayload:
        try:
            question_set = QuestionSetPayload.model_validate(json.loads(text))
        except (json.JSONDecodeError, ValidationError) as error:
            raise NotAnEntry(f"not a question set: {error}") from error
        numbers = [q.number for q in question_set.questions]
        if not numbers:
            raise NotAnEntry("not a question set: it holds no question")
        if len(set(numbers)) != len(numbers):
            raise NotAnEntry("not a question set: two questions share a number")
        unknown = sorted(
            {q.competency for q in question_set.questions} - set(COMPETENCIES)
        )
        if unknown:
            raise NotAnEntry(
                f"not a question set: {', '.join(unknown)} is no Competency"
            )
        return question_set

    def send(
        self, store: Store, student: Student, entry: QuestionSetPayload
    ) -> Entry[QuestionSetPayload]:
        return store.send_question_set(student, entry)

    def describe(self, entry: QuestionSetPayload) -> str:
        return f"{len(entry.questions)} questions"


QUESTION_SETS = QuestionSets()
