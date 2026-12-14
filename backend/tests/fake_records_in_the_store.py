from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from courses_under_test import DEMO_COURSE

from app.evidence_reading import EvidenceRecord, NothingToRead, RecordFiles
from app.repository_reading import (
    CompetencyReading,
    Fact,
    PointId,
    RepositoryReading,
    StudentToRead,
)
from app.repository_reading.storage import encode
from app.roster import Student
from app.store import (
    CopiedReadingPayload,
    EvidenceRecordPayload,
    ReadingToFreeze,
    Store,
)

FAKE_RECORDS = Path(__file__).parent / "fixtures" / "evidence-records"
DEMO_ROSTER = list(DEMO_COURSE.roster(DEMO_COURSE.roster_csv))
AFTER_THE_READING_DAY = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)


def demo_student(login: str) -> Student:
    return next(s for s in DEMO_ROSTER if s.github_login == login)


def fake_logins() -> list[str]:
    return sorted(file.stem for file in FAKE_RECORDS.glob("*.json"))


def repository_reading(student: Student, record: EvidenceRecord) -> bytes:
    assert student.evidence_project is not None
    competencies = {
        c.competency: CompetencyReading(
            c.competency,
            facts=[
                Fact(
                    cast(PointId, p.point),
                    f.text,
                    credited_to=f.credited_to,
                    link=f.link,
                )
                for p in c.points
                for f in p.facts
                if f.file is None
            ],
            nothing_found=[],
            not_visible=[cast(PointId, p.point) for p in c.points if p.not_seen],
        )
        for c in record.competencies
    }
    return encode(
        RepositoryReading(
            StudentToRead(
                student.github_login, student.group, student.evidence_project
            ),
            "main",
            AFTER_THE_READING_DAY,
            AFTER_THE_READING_DAY,
            branches_read=1,
            pull_requests_read=0,
            empty=False,
            competencies=competencies,
        )
    )


def copied_reading(record: EvidenceRecord) -> CopiedReadingPayload | None:
    facts = [
        (c.competency, p.point, f)
        for c in record.competencies
        for p in c.points
        for f in p.facts
        if f.file is not None
    ]
    if not facts:
        return None
    files = sorted({f.file for _, _, f in facts if f.file})
    return CopiedReadingPayload.model_validate(
        {
            "link": facts[0][2].link,
            "copied_at": AFTER_THE_READING_DAY.isoformat(),
            "competencies": sorted({c for c, _, _ in facts}),
            "files": [
                {"path": file, "sha256": hashlib.sha256(file.encode()).hexdigest()}
                for file in files
            ],
            "facts": [
                {
                    "point": point,
                    "file": f.file,
                    "minute": f.minute,
                    "seen": f.text,
                    "credited_to": f.credited_to,
                }
                for _, point, f in facts
            ],
        }
    )


def post_the_fake_record(store: Store, login: str) -> None:
    student = demo_student(login)
    fake = RecordFiles(FAKE_RECORDS).record(login)
    if isinstance(fake, NothingToRead):
        store.send_evidence_record(
            student,
            EvidenceRecordPayload.model_validate(
                {"standing": fake.standing, "nothing_to_read": True}
            ),
            [],
        )
        return
    assert isinstance(fake, EvidenceRecord)
    copied = copied_reading(fake)
    paths = [] if copied is None else [store.send_copied_reading(student, copied).path]
    payload = EvidenceRecordPayload.model_validate(
        {
            "standing": fake.standing,
            "copied_readings": paths,
            "competencies": [
                {
                    "competency": c.competency,
                    "provisional_band": c.provisional_band,
                    "points": [
                        {
                            "point": p.point,
                            "level": p.reading_day_level,
                            "reason": p.reason,
                            "verification": p.verification,
                        }
                        for p in c.points
                    ],
                }
                for c in fake.competencies
            ],
        }
    )
    assert student.evidence_project is not None
    store.send_evidence_record(
        student,
        payload,
        [ReadingToFreeze(student.evidence_project, repository_reading(student, fake))],
    )


def post_the_fake_records(store: Store) -> None:
    for login in fake_logins():
        post_the_fake_record(store, login)
