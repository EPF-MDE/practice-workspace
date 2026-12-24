import json
import shutil
from pathlib import Path

import pytest
from course_folders import problems, verify
from courses_under_test import DEMO_COURSE
from validator_helpers import QuestionSet, broken, checked, the

ASK_TWICE = {
    "two question marks": "Which job turned red? What did it check?",
    "a numbered list": "The queue is full.\n1. Name the job.\n2. Say what it does.",
    "a numbered list on one line": "Do this: 1) name the job, 2) say what it does.",
    "a numbered list in brackets": "Please (1) name the job and (2) say what it does.",
}
ASK_ONCE = {
    "one question mark": "Which job turned red?",
    "no question mark": "Name the job that turned red.",
    "given data with letters": "a. 500 loans\nb. 30 loans\nWhich do you read first?",
    "given data with bullets": "- 500 loans\n- 30 loans\n\nWhich do you read first?",
    "a query string": "GET /loans?page=2 answers 404. Which page is the last one?",
    "numbers that end a sentence": "Lendly runs job 1. Then job 2. Which one is red?",
}


def with_the_common_question(folder: Path, wording: str) -> Path:
    copy = shutil.copytree(DEMO_COURSE.folder, folder / "course")
    described = (copy / "eval.toml").read_text(encoding="utf-8")
    group = DEMO_COURSE.course.eval
    assert group is not None
    held = group.groups[0].common_questions["C1"].wording
    (copy / "eval.toml").write_text(
        described.replace(json.dumps(held), json.dumps(wording)), encoding="utf-8"
    )
    return copy


@pytest.mark.parametrize("wording", ASK_TWICE.values(), ids=ASK_TWICE)
def test_a_common_question_that_asks_twice_is_refused_by_name(
    tmp_path: Path, wording: str
) -> None:
    result = verify(with_the_common_question(tmp_path, wording))

    assert result.returncode != 0
    assert len(problems(result)) == 1, result.stdout
    assert all(
        named in problems(result)[0]
        for named in ("eval.toml", "Willow", "C1", "asks more than one thing")
    )


@pytest.mark.parametrize("wording", ASK_ONCE.values(), ids=ASK_ONCE)
def test_a_common_question_that_asks_once_is_accepted(
    tmp_path: Path, wording: str
) -> None:
    folder = with_the_common_question(tmp_path, wording)

    assert json.dumps(wording) in (folder / "eval.toml").read_text(encoding="utf-8")
    assert verify(folder).returncode == 0


ASKED_OF_A_STUDENT = ["wording", "follow_up", "follow_up_fallback"]


@pytest.mark.parametrize("field", ASKED_OF_A_STUDENT)
@pytest.mark.parametrize("wording", ASK_TWICE.values(), ids=ASK_TWICE)
def test_the_validator_replaces_a_question_that_asks_twice(
    field: str, wording: str
) -> None:
    def ask_twice(s: QuestionSet) -> None:
        the(s, "C1.c")[field] = wording

    result = checked("alan-willow", broken("alan-willow", ask_twice))

    assert len(result.replaced) == 1
    assert "asks more than one thing" in result.replaced[0].line()
    assert the(result.question_set, "C1.c")[field] != wording
    assert checked("alan-willow", result.question_set).passes


@pytest.mark.parametrize("field", ASKED_OF_A_STUDENT)
@pytest.mark.parametrize("wording", ASK_ONCE.values(), ids=ASK_ONCE)
def test_the_validator_keeps_a_question_that_asks_once(
    field: str, wording: str
) -> None:
    def ask_once(s: QuestionSet) -> None:
        the(s, "C1.c")[field] = wording

    assert checked("alan-willow", broken("alan-willow", ask_once)).passes
