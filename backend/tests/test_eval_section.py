import shutil
from pathlib import Path

import pytest
from conftest import MakeClient, sign_in
from course_folders import on, problems, verify
from courses_under_test import DEMO_COURSE, CourseFolder
from fastapi.testclient import TestClient

from app.course import COMPETENCIES
from app.settings import ConfigurationError, Settings

WILLOW_C1 = "Willow's common question for C1, fixture-only."
CEDAR_C2 = "Cedar's common question for C2, fixture-only."
WILLOW_CHANGED = "Willow's changed constraint, fixture-only."
CEDAR_CHANGED = "Cedar's changed constraint, fixture-only."
RULES = "The rules screen, fixture-only."


def group(name: str, session: str, questions: dict[str, str], changed: str) -> str:
    return (
        f'\n[[groups]]\nname = "{name}"\nsession = {session}\n'
        + "".join(
            f'\n[groups.common_questions.{c}]\npoint = "{c}.a"\nwording = "{wording}"\n'
            for c, wording in questions.items()
        )
        + f'\n[groups.changed_constraint]\ntowards = "C1"\nwording = "{changed}"\n'
    )


EVAL = (
    f'date = 2099-04-20\nbreak_after = "C2"\nrules = "{RULES}"\n'
    "\n[minutes]\nC1 = 50\nC2 = 50\nC3 = 50\n"
    '\n[question_types]\ndone = "show"\nredo = "apply-to-the-evidence-project"\n'
    'understand = "on-the-course-material"\nnot-yet = "on-the-course-material"\n'
    + group(
        "Willow",
        "09:00:00",
        {"C1": WILLOW_C1, "C2": "Willow, C2.", "C3": "Willow, C3."},
        WILLOW_CHANGED,
    )
    + group(
        "Cedar",
        "14:00:00",
        {"C1": "Cedar, C1.", "C2": CEDAR_C2, "C3": "Cedar, C3."},
        CEDAR_CHANGED,
    )
)


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def demo_with_eval(folder: Path, described: str | None = EVAL) -> Path:
    copy = shutil.copytree(DEMO_COURSE.folder, folder / "course")
    (copy / "eval.toml").unlink()
    if described is not None:
        (copy / "eval.toml").write_text(described, encoding="utf-8")
    return copy


def test_verify_passes_a_course_folder_with_a_complete_eval(tmp_path: Path) -> None:
    result = verify(demo_with_eval(tmp_path))

    assert result.returncode == 0, result.stdout + result.stderr


def test_a_course_folder_without_an_eval_is_served_as_before(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    folder = demo_with_eval(tmp_path, None)

    assert verify(folder).returncode == 0
    client = make_client(settings=on(test_settings, folder))
    assert client.get("/api/course").json()["name"] == "Demo course"


def without_lines(*starting: str) -> str:
    return "".join(
        line for line in EVAL.splitlines(keepends=True) if not line.startswith(starting)
    )


def without_cedars_common_question_for_c2() -> str:
    return EVAL.replace(
        f'\n[groups.common_questions.C2]\npoint = "C2.a"\nwording = "{CEDAR_C2}"\n',
        "",
    )


@pytest.mark.parametrize(
    ("described", "named"),
    [
        pytest.param(
            without_cedars_common_question_for_c2(),
            ["Cedar", "common question", "C2"],
            id="a Group without its common question for one Competency",
        ),
        pytest.param(
            EVAL[: EVAL.index('\n[[groups]]\nname = "Cedar"')],
            ["Cedar"],
            id="a Group of course.toml the Eval leaves out",
        ),
        pytest.param(
            EVAL.replace('name = "Cedar"', 'name = "Oak"'),
            ["Oak"],
            id="a Group that does not exist",
        ),
        pytest.param(
            EVAL.replace(
                "[groups.common_questions.C3]", "[groups.common_questions.C4]"
            ),
            ["C4"],
            id="a common question for a Competency that does not exist",
        ),
        pytest.param(
            EVAL.replace('towards = "C1"', 'towards = "C7"', 1),
            ["C7"],
            id="a changed constraint towards a Competency that does not exist",
        ),
        pytest.param(
            EVAL.replace('point = "C2.a"', 'point = "C2.z"', 1),
            ["C2.z"],
            id="a point that does not exist",
        ),
        pytest.param(
            EVAL.replace('point = "C1.a"\n', "", 1),
            ["point"],
            id="a common question that names no point",
        ),
        pytest.param(
            EVAL.replace('done = "show"', 'finished = "show"'),
            ["finished"],
            id="a level that does not exist",
        ),
        pytest.param(
            without_lines("redo = "),
            ["redo"],
            id="a level with no question type",
        ),
        pytest.param(
            EVAL.replace('redo = "apply-to-the-evidence-project"', 'redo = "guess"'),
            ["redo"],
            id="a question type that does not exist",
        ),
        pytest.param(
            without_lines("C2 = "),
            ["minutes", "C2"],
            id="a Competency with no minutes",
        ),
        pytest.param(
            EVAL.replace("C3 = 50", "C3 = 50\nC5 = 50"),
            ["minutes", "C5"],
            id="minutes for a Competency that does not exist",
        ),
        pytest.param(
            EVAL.replace("C2 = 50", "C2 = 0"),
            ["minutes", "C2"],
            id="a Competency with no positive minutes",
        ),
        pytest.param(
            EVAL + group("Cedar", "15:00:00", {"C1": "x", "C2": "y", "C3": "z"}, "w"),
            ["Cedar", "twice"],
            id="a Group described twice",
        ),
        pytest.param(
            EVAL.replace("date = 2099-04-20", "date = 2099-04-20\nroom = 12"),
            ["room", "Eval"],
            id="a key that is no part of an Eval",
        ),
        pytest.param(
            without_lines("break_after = "),
            ["break_after"],
            id="no break",
        ),
        pytest.param(
            EVAL.replace('break_after = "C2"', 'break_after = "C3"'),
            ["break_after"],
            id="a break after the last Competency",
        ),
        pytest.param(
            without_lines("session = 14"),
            ["session"],
            id="a Group with no session time",
        ),
        pytest.param(without_lines("date = "), ["date"], id="no date"),
        pytest.param(
            EVAL.replace("date = 2099-04-20", "date = 2099-04-01"),
            ["Reading Day"],
            id="an Eval before the Reading Day",
        ),
        pytest.param(
            EVAL.replace(RULES, "  "),
            ["rules"],
            id="an empty rules screen",
        ),
        pytest.param(
            EVAL.replace(CEDAR_CHANGED, ""),
            ["changed_constraint", "wording"],
            id="a changed constraint with no text",
        ),
    ],
)
def test_verify_refuses_an_incomplete_or_inconsistent_eval_and_says_why(
    tmp_path: Path, described: str, named: list[str]
) -> None:
    result = verify(demo_with_eval(tmp_path, described))

    assert result.returncode != 0
    assert problems(result), result.stdout
    assert all("eval.toml" in p for p in problems(result)), problems(result)
    assert any(all(word in p for word in named) for p in problems(result)), problems(
        result
    )


def test_verify_names_every_problem_of_the_eval_at_once(tmp_path: Path) -> None:
    described = (
        without_cedars_common_question_for_c2()
        .replace('point = "C1.a"', 'point = "C1.z"', 1)
        .replace('done = "show"\n', "")
    )

    result = verify(demo_with_eval(tmp_path, described))

    assert len(problems(result)) == 3, result.stdout


def test_the_app_refuses_to_start_on_an_incomplete_eval(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    folder = demo_with_eval(tmp_path, without_cedars_common_question_for_c2())

    with pytest.raises(ConfigurationError, match="eval.toml"):
        make_client(settings=on(test_settings, folder))


def every_get(client: TestClient) -> list[str]:
    described = client.get("/openapi.json").json()["paths"]
    paths = [path for path, methods in described.items() if "get" in methods]
    return sorted(
        {
            path.replace("{competency}", competency)
            for path in paths
            for competency in COMPETENCIES
            if "{" not in path.replace("{competency}", "")
        }
    )


def test_no_api_response_gives_a_student_a_common_question_or_changed_constraint(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    client = make_client(settings=on(test_settings, demo_with_eval(tmp_path)))
    held_back = [WILLOW_C1, CEDAR_C2, WILLOW_CHANGED, CEDAR_CHANGED, RULES]

    for student in DEMO_COURSE.one_per_group:
        sign_in(client, student.github_id)
        for path in every_get(client):
            body = client.get(path).text
            assert not [text for text in held_back if text in body], path
