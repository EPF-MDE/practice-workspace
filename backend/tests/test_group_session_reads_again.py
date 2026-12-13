import json
from pathlib import Path

import pytest
from conftest import MakeClient, sign_in, store_on
from courses_under_test import DEMO_COURSE, CourseFolder
from fake_github import FakeGitHub

from app.posting import QUESTION_SETS, post
from app.roster import Student
from app.settings import Settings
from app.store import GitHubStore

INSTRUCTOR = 9001


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def question_set(wording: str) -> str:
    return json.dumps(
        {
            "questions": [
                {
                    "number": 1,
                    "competency": "C1",
                    "point": "C1.a",
                    "reading_day_level": "done",
                    "type": "show",
                    "section": "the-queue",
                    "wording": wording,
                    "expectation": {"done": "names the queue"},
                    "follow_up": "Show it",
                    "follow_up_fallback": "In the link you just gave, show it",
                }
            ]
        }
    )


def wording(store: GitHubStore, student: Student) -> str | None:
    written = store.record(student).question_set()
    return None if written is None else written.payload.questions[0].wording


def test_opening_a_group_reads_again_what_the_command_posted_meanwhile(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    github = FakeGitHub()
    instance_store = store_on(github)
    instructor = make_client(
        settings=test_settings.model_copy(update={"instructor_github_id": INSTRUCTOR}),
        store=instance_store,
    )
    sign_in(instructor, INSTRUCTOR)
    roster = list(instructor.app.state.roster.current())  # type: ignore[attr-defined]
    willow = [s for s in roster if s.group == "Willow"]
    cedar = [s for s in roster if s.group == "Cedar"]
    for student in roster:
        assert wording(instance_store, student) is None
        (tmp_path / f"{student.github_login}.json").write_text(
            question_set(f"Posted for {student.github_login}"), encoding="utf-8"
        )

    posted = post(tmp_path, QUESTION_SETS, roster, store_on(github))

    assert posted.exit_code == 0
    assert all(wording(instance_store, s) is None for s in roster)
    assert instructor.post("/api/instructor/groups/Willow/open").status_code == 200
    assert [wording(instance_store, s) for s in willow] == [
        f"Posted for {s.github_login}" for s in willow
    ]
    assert all(wording(instance_store, s) is None for s in cedar)


def test_opening_a_group_already_open_reads_nothing_again(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    github = FakeGitHub()
    instance_store = store_on(github)
    instructor = make_client(
        settings=test_settings.model_copy(update={"instructor_github_id": INSTRUCTOR}),
        store=instance_store,
    )
    sign_in(instructor, INSTRUCTOR)
    roster = list(instructor.app.state.roster.current())  # type: ignore[attr-defined]
    willow = [s for s in roster if s.group == "Willow"]
    for wording_now in ("Before the session", "During the session"):
        for student in willow:
            (tmp_path / f"{student.github_login}.json").write_text(
                question_set(wording_now), encoding="utf-8"
            )
        post(tmp_path, QUESTION_SETS, willow, store_on(github))
        instructor.post("/api/instructor/groups/Willow/open")

    assert instructor.post("/api/instructor/groups/Willow/open").status_code == 409
    assert [wording(instance_store, s) for s in willow] == [
        "Before the session" for _ in willow
    ]
