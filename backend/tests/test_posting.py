import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import store_on
from courses_under_test import TWO_GROUP_FIXTURE
from fake_github import FakeGitHub

from app.posting import QUESTION_SETS, Pace, main, post
from app.roster import Repository, Student
from app.settings import Settings
from app.store import GitHubStore

ROSTER = list(TWO_GROUP_FIXTURE.roster(TWO_GROUP_FIXTURE.roster_csv))
ADA, GRACE, MARGARET = ROSTER[0], ROSTER[1], ROSTER[2]


def question_set(wording: str = "Why a queue?", questions: int = 2) -> Any:
    return {
        "questions": [
            {
                "number": n,
                "competency": "C1",
                "point": "C1.a",
                "reading_day_level": "done",
                "type": "show",
                "section": "the-queue",
                "wording": f"{wording} ({n})",
                "expectation": {"done": "names the queue"},
                "follow_up": "Show it",
                "follow_up_fallback": "In the link you just gave, show it",
            }
            for n in range(1, questions + 1)
        ]
    }


def write(folder: Path, login: str, content: Any) -> None:
    folder.mkdir(exist_ok=True)
    text = content if isinstance(content, str) else json.dumps(content)
    (folder / f"{login}.json").write_text(text, encoding="utf-8")


def wordings(store: GitHubStore, student: Student) -> list[str] | None:
    written = store.record(student).question_set()
    return None if written is None else [q.wording for q in written.payload.questions]


@pytest.fixture
def github() -> FakeGitHub:
    return FakeGitHub()


def test_every_file_is_posted_and_a_separate_store_reads_it(
    tmp_path: Path, github: FakeGitHub
) -> None:
    write(tmp_path, ADA.github_login, question_set("Ada"))
    write(tmp_path, GRACE.github_login, question_set("Grace", questions=3))

    report = post(tmp_path, QUESTION_SETS, ROSTER, store_on(github))

    assert report.exit_code == 0
    assert report.failed == {}
    assert report.done == {
        ADA.github_login: "question set version 1 written, 2 questions",
        GRACE.github_login: "question set version 1 written, 3 questions",
    }
    separate = store_on(github)
    assert wordings(separate, ADA) == ["Ada (1)", "Ada (2)"]
    assert wordings(separate, GRACE) == ["Grace (1)", "Grace (2)", "Grace (3)"]
    assert wordings(separate, MARGARET) is None


def test_only_the_named_students_are_posted(tmp_path: Path, github: FakeGitHub) -> None:
    for student in (ADA, GRACE):
        write(tmp_path, student.github_login, question_set())

    report = post(
        tmp_path, QUESTION_SETS, ROSTER, store_on(github), only=[GRACE.github_login]
    )

    assert list(report.done) == [GRACE.github_login]
    separate = store_on(github)
    assert wordings(separate, ADA) is None
    assert wordings(separate, GRACE) is not None


def test_posting_again_supersedes_the_students_set(
    tmp_path: Path, github: FakeGitHub
) -> None:
    write(tmp_path, ADA.github_login, question_set("First"))
    post(tmp_path, QUESTION_SETS, ROSTER, store_on(github))
    write(tmp_path, ADA.github_login, question_set("Second", questions=1))

    report = post(tmp_path, QUESTION_SETS, ROSTER, store_on(github))

    assert report.done == {
        ADA.github_login: "question set version 2 written, 1 questions"
    }
    assert wordings(store_on(github), ADA) == ["Second (1)"]


def test_a_refused_file_writes_nothing_for_its_student_and_stops_no_other(
    tmp_path: Path, github: FakeGitHub
) -> None:
    write(tmp_path, ADA.github_login, "{not json")
    write(tmp_path, GRACE.github_login, {"questions": []})
    write(tmp_path, MARGARET.github_login, question_set())
    write(tmp_path, "nobody-here", question_set())

    report = post(
        tmp_path,
        QUESTION_SETS,
        ROSTER,
        store_on(github),
        only=[
            ADA.github_login,
            GRACE.github_login,
            MARGARET.github_login,
            "nobody-here",
            "no-file",
        ],
    )

    assert report.exit_code == 1
    assert list(report.done) == [MARGARET.github_login]
    assert sorted(report.failed) == sorted(
        [ADA.github_login, GRACE.github_login, "nobody-here", "no-file"]
    )
    assert report.failed[ADA.github_login].startswith("not a question set")
    assert report.failed[GRACE.github_login] == (
        "not a question set: it holds no question"
    )
    assert report.failed["nobody-here"] == "nobody-here.json names nobody on the Roster"
    assert report.failed["no-file"].startswith("no file no-file.json")
    separate = store_on(github)
    assert wordings(separate, ADA) is None
    assert wordings(separate, GRACE) is None
    assert wordings(separate, MARGARET) is not None


@pytest.mark.parametrize(
    "question",
    [
        {"competency": "C9"},
        {"number": 1},
        {"type": "an-essay"},
        {"wording": None},
        {"point": None},
    ],
    ids=[
        "no-such-competency",
        "a-number-twice",
        "no-such-type",
        "no-wording",
        "no-point",
    ],
)
def test_a_question_set_that_does_not_hold_is_refused(
    tmp_path: Path, github: FakeGitHub, question: dict[str, Any]
) -> None:
    content = question_set()
    content["questions"][1].update(question)
    write(tmp_path, ADA.github_login, content)

    report = post(tmp_path, QUESTION_SETS, ROSTER, store_on(github))

    assert report.failed[ADA.github_login].startswith("not a question set")
    assert github.write_requests == 0


def test_a_failure_while_posting_is_reported_and_the_others_are_written(
    tmp_path: Path, github: FakeGitHub
) -> None:
    write(tmp_path, ADA.github_login, question_set("x" * 70_000))
    write(tmp_path, GRACE.github_login, question_set())

    report = post(tmp_path, QUESTION_SETS, ROSTER, store_on(github))

    assert report.exit_code == 1
    assert report.failed[ADA.github_login].startswith("SendTooLarge")
    assert list(report.done) == [GRACE.github_login]
    assert wordings(store_on(github), GRACE) is not None


def test_a_dry_run_writes_nothing_and_says_what_it_would_write(
    tmp_path: Path, github: FakeGitHub
) -> None:
    write(tmp_path, ADA.github_login, question_set())
    write(tmp_path, "nobody-here", question_set())

    report = post(tmp_path, QUESTION_SETS, ROSTER, None)

    assert report.done == {ADA.github_login: "would write a question set, 2 questions"}
    assert report.failed == {
        "nobody-here": "nobody-here.json names nobody on the Roster"
    }
    assert github.write_requests == 0


def test_the_command_prints_who_was_done_and_who_failed_and_exits_with_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "sets"
    write(folder, ADA.github_login, question_set())
    write(folder, GRACE.github_login, "{}")
    settings = Settings(
        _env_file=None,
        course_folder=str(TWO_GROUP_FIXTURE.folder),
        roster_file=str(TWO_GROUP_FIXTURE.roster_file),
    )

    code = main(["question-sets", str(folder), "--dry-run"], settings)

    printed = capsys.readouterr().out.splitlines()
    assert code == 1
    assert printed[:2] == [
        "1 done, 1 failed",
        f"  {ADA.github_login}: would write a question set, 2 questions",
    ]
    assert printed[2].startswith(f"  {GRACE.github_login}: FAILED, not a question set")


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def test_writes_keep_under_githubs_limits_with_a_margin(tmp_path: Path) -> None:
    github, clock = FakeGitHub(), FakeClock()
    writes: list[float] = []

    def counted(request: httpx.Request) -> httpx.Response:
        if request.method != "GET":
            writes.append(clock())
        return github.handle(request)

    http = httpx.Client(
        base_url="https://api.github.com", transport=httpx.MockTransport(counted)
    )
    store = GitHubStore(http, github.repository, github.store_app_slug)
    many = [
        Student(5000 + n, f"student-{n}", f"Student {n}", "Willow", Repository("x/y"))
        for n in range(260)
    ]
    for student in many:
        write(tmp_path, student.github_login, question_set(questions=1))

    report = post(
        tmp_path, QUESTION_SETS, many, store, pace=Pace(clock=clock, sleep=clock.sleep)
    )

    assert len(report.done) == 260
    assert len(writes) == 520
    assert max(sum(1 for t in writes if s <= t < s + 60) for s in writes) <= 60
    assert max(sum(1 for t in writes if s <= t < s + 3600) for s in writes) <= 400
