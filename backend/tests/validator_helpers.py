import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from courses_under_test import DEMO_COURSE

from app.content import banding_anchors
from app.evidence_reading import RecordFiles
from app.validator import Checked, check

FIXTURES = Path(__file__).parent / "fixtures"
VALID_SETS = FIXTURES / "validator-sets"
RECORDS = FIXTURES / "evidence-records"
FICTIONAL_STUDENTS = sorted(f.stem for f in VALID_SETS.glob("*.json"))
ROSTER = {s.github_login: s for s in DEMO_COURSE.roster(DEMO_COURSE.roster_csv)}
ANCHORS = banding_anchors(DEMO_COURSE.folder)

QuestionSet = dict[str, Any]
Question = dict[str, Any]


def valid_set(login: str) -> QuestionSet:
    loaded: QuestionSet = json.loads(
        (VALID_SETS / f"{login}.json").read_text(encoding="utf-8")
    )
    return loaded


def checked(login: str, question_set: QuestionSet) -> Checked:
    return check(
        question_set,
        ROSTER[login],
        RecordFiles(RECORDS).record(login),
        DEMO_COURSE.course,
        ANCHORS,
    )


def broken(login: str, change: Callable[[QuestionSet], object]) -> QuestionSet:
    question_set = copy.deepcopy(valid_set(login))
    change(question_set)
    return question_set


def questions(question_set: QuestionSet, competency: str) -> list[Question]:
    return [
        q
        for q in question_set["questions"]
        if q["competency"] == competency and q["type"] != "changed-constraint"
    ]


def the(question_set: QuestionSet, point: str, of_type: str | None = None) -> Question:
    return next(
        q
        for q in question_set["questions"]
        if q.get("point") == point and of_type in (None, q["type"])
    )


def anchor_lines() -> list[str]:
    return [
        line.removeprefix("- ").strip()
        for text in ANCHORS.values()
        for line in text.splitlines()
        if line.strip()
    ]
