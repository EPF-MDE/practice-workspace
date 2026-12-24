import json
from pathlib import Path

import pytest
from courses_under_test import DEMO_COURSE
from validator_helpers import (
    ANCHORS,
    RECORDS,
    ROSTER,
    QuestionSet,
    broken,
    checked,
    questions,
    the,
    valid_set,
)

from app.evidence_reading import RecordFiles
from app.validator import check


def swap(s: QuestionSet, one: str, other: str) -> None:
    held = s["questions"]
    i, j = held.index(the(s, one)), held.index(the(s, other))
    held[i], held[j] = held[j], held[i]
    held[i]["number"], held[j]["number"] = held[j]["number"], held[i]["number"]


@pytest.mark.parametrize(
    ("login", "competency", "asked"),
    [
        ("alan-willow", "C2", ["common", "course-material", "show"]),
        ("hedy-cedar", "C1", ["common", "course-material", "apply"]),
        (
            "katherine-cedar",
            "C1",
            ["common", "course-material", "course-material", "justification"],
        ),
    ],
)
def test_a_competency_climbs_from_the_course_material_to_the_students_own_work(
    login: str, competency: str, asked: list[str]
) -> None:
    result = checked(login, valid_set(login))

    assert result.passes
    assert [q["type"] for q in questions(result.question_set, competency)] == asked


@pytest.mark.parametrize(
    ("login", "one", "other"),
    [
        ("alan-willow", "C2.b", "C2.c"),
        ("hedy-cedar", "C1.c", "C1.d"),
        ("grace-cedar", "C1.c", "C1.d"),
    ],
)
def test_drawn_questions_in_another_order_are_put_back_and_none_is_lost(
    login: str, one: str, other: str
) -> None:
    result = checked(login, broken(login, lambda s: swap(s, one, other)))

    assert result.passes
    assert result.question_set["questions"] == valid_set(login)["questions"]


def test_applying_a_point_comes_before_showing_a_promised_one(tmp_path: Path) -> None:
    login = "margaret-willow"
    record = json.loads((RECORDS / f"{login}.json").read_text(encoding="utf-8"))
    for held in (p for c in record["competencies"] for p in c["points"]):
        if held["point"] == "C1.c":
            held["reading_day_level"] = "redo"
    (tmp_path / f"{login}.json").write_text(json.dumps(record), encoding="utf-8")

    def apply_c1_c(s: QuestionSet) -> None:
        s["promised"] = ["C1.a", "C1.c"]
        the(s, "C1.c").update(type="apply", reading_day_level="redo")

    result = check(
        broken(login, apply_c1_c),
        ROSTER[login],
        RecordFiles(tmp_path).record(login),
        DEMO_COURSE.course,
        ANCHORS,
    )

    assert result.passes
    asked = questions(result.question_set, "C1")
    assert [(q["number"], q["point"]) for q in asked] == [
        (1, "C1.b"),
        (2, "C1.c"),
        (3, "C1.a"),
    ]


def test_a_question_that_fails_leaves_the_good_one_beside_it_in_place() -> None:
    def show_too_early_and_lack_a_section(s: QuestionSet) -> None:
        swap(s, "C2.b", "C2.c")
        del the(s, "C2.c")["section"]

    result = checked(
        "alan-willow", broken("alan-willow", show_too_early_and_lack_a_section)
    )

    assert len(result.replaced) == 1
    good = the(valid_set("alan-willow"), "C2.b")
    assert the(result.question_set, "C2.b") == good
