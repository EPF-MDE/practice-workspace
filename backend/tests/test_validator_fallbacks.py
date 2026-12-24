import re
import shutil
from pathlib import Path

import pytest
from courses_under_test import DEMO_COURSE
from validator_helpers import (
    ANCHORS,
    FICTIONAL_STUDENTS,
    RECORDS,
    ROSTER,
    Question,
    QuestionSet,
    broken,
    checked,
    the,
)

from app.course import load_course
from app.evidence_reading import RecordFiles
from app.validator import check

FIRST_PERSON = re.compile(r"\b(I|my|me|mine|myself)\b", re.IGNORECASE)
PROOF_OF_C1_A = "A README that states the number before it describes the design."


def without_expectations(s: QuestionSet) -> None:
    for question in s["questions"]:
        question["expectation"] = {}


def asked(question: Question) -> list[str]:
    return [
        question[field]
        for field in ("wording", "follow_up", "follow_up_fallback")
        if field in question
    ]


@pytest.mark.parametrize("login", FICTIONAL_STUDENTS)
def test_every_fallback_question_asks_the_student_one_thing_and_passes(
    login: str,
) -> None:
    result = checked(login, broken(login, without_expectations))
    built = result.question_set["questions"]

    assert len(result.replaced) == len(built)
    assert checked(login, result.question_set).passes
    for question in built:
        for wording in asked(question):
            assert wording.count("?") <= 1, wording
            assert not FIRST_PERSON.search(wording), wording


@pytest.mark.parametrize(
    ("login", "point", "held"),
    [
        ("margaret-willow", "C1.c", "A part of your project sized from its number"),
        ("grace-cedar", "C2.b", "The rule on your project's main branch"),
        (
            "alan-willow",
            "C1.d",
            "show that you can say where your design stops holding.",
        ),
    ],
)
def test_a_fallback_question_says_the_course_folders_words_to_the_student(
    login: str, point: str, held: str
) -> None:
    result = checked(login, broken(login, without_expectations))

    assert held in the(result.question_set, point)["wording"]


def the_fallback_with_the_proof(folder: Path, proof: str) -> Question:
    copy = shutil.copytree(DEMO_COURSE.folder, folder / "course")
    written = (copy / "c1.md").read_text(encoding="utf-8")
    assert PROOF_OF_C1_A in written
    (copy / "c1.md").write_text(written.replace(PROOF_OF_C1_A, proof), encoding="utf-8")
    course = load_course(copy).course
    assert course is not None
    login = "margaret-willow"
    result = check(
        broken(login, without_expectations),
        ROSTER[login],
        RecordFiles(RECORDS).record(login),
        course,
        ANCHORS,
    )
    return the(result.question_set, "C1.a")


@pytest.mark.parametrize(
    "proof",
    [
        "Which number comes first? Which design follows?",
        "My README: 1) the number, 2) the design.",
    ],
)
def test_a_proof_that_asks_twice_still_gives_a_fallback_question(
    tmp_path: Path, proof: str
) -> None:
    question = the_fallback_with_the_proof(tmp_path, proof)

    assert question["type"] == "show"
    assert "C1.a" in question["wording"]
    assert proof not in question["wording"]


def test_only_the_words_about_the_student_change_person(tmp_path: Path) -> None:
    question = the_fallback_with_the_proof(
        tmp_path,
        "The I/O limit of `GET /me`, which I measured myself. "
        "I'm the one who wrote it in my README, and it helps me.",
    )

    assert question["wording"].endswith(
        "The I/O limit of GET /me, which you measured yourself. "
        "You're the one who wrote it in your README, and it helps you."
    )


def test_a_fallback_question_never_takes_another_points_expectation() -> None:
    def write_twice_on_one_point(s: QuestionSet) -> None:
        twice = {**the(s, "C1.c"), "expectation": dict(the(s, "C1.c")["expectation"])}
        twice["expectation"]["understand"] = "The queue is sized from the number."
        the(s, "C1.d").update(twice)

    result = checked("alan-willow", broken("alan-willow", write_twice_on_one_point))

    assert len(result.replaced) == 1
    expected = the(result.question_set, "C1.d")["expectation"]
    assert set(expected) == {"done", "redo", "understand", "not-yet"}
    assert "The queue is sized from the number." not in expected.values()
