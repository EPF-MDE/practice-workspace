from __future__ import annotations

import json
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from app.course import COMPETENCIES, Course
from app.roster import Student
from app.store import CopiedReadingPayload, Store

from .kinds import Refused


class CopiedReadingsFile(BaseModel):
    readings: list[CopiedReadingPayload]


@dataclass(frozen=True)
class CopiedReadings:
    course: Course

    def parse(self, text: str, student: Student) -> CopiedReadingsFile:
        try:
            file = CopiedReadingsFile.model_validate(json.loads(text))
        except (json.JSONDecodeError, ValidationError) as error:
            raise Refused(f"not copied readings: {error}") from error
        links = [reading.link for reading in file.readings]
        if not links:
            raise Refused("not copied readings: it holds none")
        if len(set(links)) != len(links):
            raise Refused("not copied readings: two are of the same link")
        for reading in file.readings:
            self._check_against_the_course(reading, student)
        return file

    def _check_against_the_course(
        self, reading: CopiedReadingPayload, student: Student
    ) -> None:
        unknown = sorted(set(reading.competencies) - set(COMPETENCIES))
        if unknown:
            raise Refused(
                f"not copied readings: {reading.link}: {', '.join(unknown)} is no "
                "Competency"
            )
        known = {
            point.id
            for competency in reading.competencies
            for point in self.course.competencies[competency]
            .content.for_group(student.group)
            .points
        }
        strangers = sorted({fact.point for fact in reading.facts} - known)
        if strangers:
            raise Refused(
                f"not copied readings: {reading.link}: {', '.join(strangers)} is no "
                f"point of {', '.join(reading.competencies)}"
            )

    def writes(self, entry: CopiedReadingsFile) -> int:
        return len(entry.readings)

    def send(self, store: Store, student: Student, entry: CopiedReadingsFile) -> str:
        for reading in entry.readings:
            store.send_copied_reading(student, reading)
        return self.would_write(entry)

    def would_write(self, entry: CopiedReadingsFile) -> str:
        return f"{len(entry.readings)} copied readings"

    def describe(self, student: Student, entry: CopiedReadingsFile) -> str:
        return ", ".join(f"{r.link} {len(r.facts)} facts" for r in entry.readings)


def copied_readings(course: Course) -> CopiedReadings:
    return CopiedReadings(course)
