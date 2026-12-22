from collections.abc import Callable

import pytest
from validator_helpers import (
    FICTIONAL_STUDENTS,
    QuestionSet,
    anchor_lines,
    broken,
    checked,
    questions,
    the,
    valid_set,
)

NEEDS_WORK = "Needs Work"


@pytest.mark.parametrize("login", FICTIONAL_STUDENTS)
def test_each_fictional_students_valid_set_passes_as_it_is(login: str) -> None:
    result = checked(login, valid_set(login))

    assert result.passes, [r.line() for r in result.replaced]
    assert result.question_set["questions"] == valid_set(login)["questions"]


def _alter_the_common_question(s: QuestionSet) -> None:
    s["questions"][0]["wording"] += " Explain."


def _swap_the_drawn_points(s: QuestionSet) -> None:
    s["questions"][1], s["questions"][2] = s["questions"][2], s["questions"][1]


def _drop_the_justification(s: QuestionSet) -> None:
    s["questions"].remove(the(s, "C1.a", "justification"))


def _drop_its_warning(s: QuestionSet) -> None:
    q = the(s, "C1.a", "justification")
    q["wording"] = q["wording"].split(" Without")[0]


def _move_it_before_a_drawn_question(s: QuestionSet) -> None:
    q = the(s, "C1.a", "justification")
    s["questions"].remove(q)
    s["questions"].insert(2, q)


def _add_a_justification_none_is_due(s: QuestionSet) -> None:
    j = dict(the(valid_set("katherine-cedar"), "C1.a", "justification"))
    s["questions"].insert(3, j)


def _leak_an_anchor(s: QuestionSet) -> None:
    s["questions"][1]["wording"] += " " + anchor_lines()[0]


def _leak_its_expectation(s: QuestionSet) -> None:
    q = s["questions"][1]
    q["wording"] += " " + q["expectation"]["done"]


def _mismatch_a_type(s: QuestionSet) -> None:
    the(s, "C1.c")["type"] = "show"


def _drop_an_expectation(s: QuestionSet) -> None:
    del s["questions"][2]["expectation"]["not-yet"]


def _drop_a_fallback_wording(s: QuestionSet) -> None:
    del s["questions"][2]["follow_up_fallback"]


def _cite_a_section_that_does_not_exist(s: QuestionSet) -> None:
    s["questions"][2]["section"] = "no-such-section"


def _aim_at_no_point(s: QuestionSet) -> None:
    s["questions"][2]["point"] = "C1.z"


def _move_to_another_groups_project(s: QuestionSet) -> None:
    q = the(s, "C1.a", "show")
    q["wording"] = q["wording"].replace("Lendly", "Skywatch")


def _end_the_set_with_a_question_of_a_type_the_eval_dropped(s: QuestionSet) -> None:
    dropped = {"number": 10, "competency": "C1", "type": "dropped", "wording": "x"}
    s["questions"].append(dropped)


def _drop_the_common_question(s: QuestionSet) -> None:
    del s["questions"][0]


def _move_the_common_question_after_a_drawn_one(s: QuestionSet) -> None:
    s["questions"][0], s["questions"][1] = s["questions"][1], s["questions"][0]


def _give_a_question_no_type_there_is(s: QuestionSet) -> None:
    s["questions"][2]["type"] = "riddle"


def _drop_the_follow_up_of_a_question_on_the_course_material(s: QuestionSet) -> None:
    del the(s, "C1.c", "course-material")["follow_up"]


BROKEN_WAYS: list[tuple[str, Callable[[QuestionSet], None], int]] = [
    ("alan-willow", _alter_the_common_question, 1),
    ("grace-cedar", _swap_the_drawn_points, 2),
    ("katherine-cedar", _drop_the_justification, 1),
    ("katherine-cedar", _drop_its_warning, 1),
    ("katherine-cedar", _move_it_before_a_drawn_question, 2),
    ("alan-willow", _add_a_justification_none_is_due, 1),
    ("margaret-willow", _leak_an_anchor, 1),
    ("ida-willow", _leak_its_expectation, 1),
    ("alan-willow", _mismatch_a_type, 1),
    ("mary-cedar", _drop_an_expectation, 1),
    ("hedy-cedar", _drop_a_fallback_wording, 1),
    ("ida-willow", _cite_a_section_that_does_not_exist, 1),
    ("margaret-willow", _aim_at_no_point, 1),
    ("margaret-willow", _move_to_another_groups_project, 1),
    ("grace-cedar", _end_the_set_with_a_question_of_a_type_the_eval_dropped, 1),
    ("alan-willow", _drop_the_common_question, 1),
    ("alan-willow", _move_the_common_question_after_a_drawn_one, 2),
    ("alan-willow", _give_a_question_no_type_there_is, 1),
    ("alan-willow", _drop_the_follow_up_of_a_question_on_the_course_material, 1),
]


@pytest.mark.parametrize(
    ("login", "change", "replaced"),
    BROKEN_WAYS,
    ids=[f"{login}{change.__name__}" for login, change, _ in BROKEN_WAYS],
)
def test_each_broken_question_is_replaced_and_reported_and_the_result_passes(
    login: str, change: Callable[[QuestionSet], None], replaced: int
) -> None:
    result = checked(login, broken(login, change))

    assert not result.passes
    assert len(result.replaced) == replaced, [r.line() for r in result.replaced]
    assert all(r.why for r in result.replaced)
    assert checked(login, result.question_set).passes


def test_the_evidence_plans_promises_are_drawn_before_any_other_point() -> None:
    def forget_the_promises(s: QuestionSet) -> None:
        s["promised"] = []

    def promise_another(s: QuestionSet) -> None:
        s["promised"] = ["C1.d", "C2.b", "C3.b"]

    assert checked("grace-cedar", valid_set("grace-cedar")).passes
    assert checked("grace-cedar", broken("grace-cedar", forget_the_promises)).passes
    reordered = checked("grace-cedar", broken("grace-cedar", promise_another))
    assert [q["point"] for q in questions(reordered.question_set, "C1")] == [
        "C1.b",
        "C1.d",
        "C1.c",
    ]


def test_a_point_at_the_edge_of_the_provisional_band_comes_before_one_not() -> None:
    def draw_the_point_not_at_the_edge_first(s: QuestionSet) -> None:
        at_the_edge, not_at_it = the(s, "C2.b"), the(s, "C2.c")
        i, j = s["questions"].index(at_the_edge), s["questions"].index(not_at_it)
        s["questions"][i], s["questions"][j] = not_at_it, at_the_edge

    result = checked(
        "margaret-willow",
        broken("margaret-willow", draw_the_point_not_at_the_edge_first),
    )

    assert [q["point"] for q in questions(result.question_set, "C2")] == [
        "C2.a",
        "C2.b",
        "C2.c",
    ]


def test_points_declared_and_not_verified_come_before_points_proven() -> None:
    def draw_a_proven_point_first(s: QuestionSet) -> None:
        proven = dict(the(valid_set("margaret-willow"), "C1.a"))
        the(s, "C1.c").update(proven)

    result = checked("alan-willow", broken("alan-willow", draw_a_proven_point_first))

    drawn = [q["point"] for q in questions(result.question_set, "C1")[1:]]
    assert sorted(drawn) == ["C1.c", "C1.d"]


def test_the_justification_ends_its_competency() -> None:
    result = checked(
        "katherine-cedar", broken("katherine-cedar", _drop_the_justification)
    )
    built = result.question_set

    assert questions(built, "C1")[-1]["type"] == "justification"
    assert [q["type"] for q in built["questions"]].count("justification") == 1


def test_a_fallback_justification_keeps_its_type_and_its_warning() -> None:
    result = checked("katherine-cedar", broken("katherine-cedar", _drop_its_warning))
    justification = questions(result.question_set, "C1")[-1]

    assert justification["type"] == "justification"
    assert NEEDS_WORK in justification["wording"]


def test_a_fallback_question_is_of_the_type_its_points_level_calls_for() -> None:
    result = checked("alan-willow", broken("alan-willow", _mismatch_a_type))
    fallback = the(result.question_set, "C1.c")

    assert fallback["type"] == "course-material"
    assert fallback["reading_day_level"] == "understand"
    assert fallback["section"] == "closing"
    assert fallback["follow_up"] and fallback["follow_up_fallback"]


def test_with_nothing_to_read_every_drawn_question_is_on_the_course_material() -> None:
    def declare_the_top_level(s: QuestionSet) -> None:
        q = the(s, "C1.a")
        q.update(type="show", reading_day_level="done", follow_up_link="https://x.y")

    result = checked("mary-cedar", broken("mary-cedar", declare_the_top_level))

    assert len(result.replaced) == 1
    drawn = [q for q in result.question_set["questions"] if "section" in q]
    assert drawn and {q["type"] for q in drawn} == {"course-material"}
