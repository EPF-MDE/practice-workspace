import json
from pathlib import Path
from typing import Any

import posthog
import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import (
    ADA,
    Clock,
    answer,
    answer_until,
    fixture_set,
    pass_the_rules_and_the_sample,
    post_set,
    screen,
    start_eval,
)
from fastapi.testclient import TestClient

from app.auth import FakeIdentity
from app.main import create_app
from app.roster import Student
from app.settings import Settings
from app.store import EvalAnswerPayload, InMemoryStore, StoreUnavailable

ADA_LOGIN = "ada-willow"


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def worded(wording: str) -> dict[str, Any]:
    question_set = fixture_set(ADA_LOGIN)
    question_set["questions"][0]["wording"] = wording
    return question_set


def test_the_set_written_before_opening_is_served_and_one_written_during_is_not(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    eval_ = start_eval(make_client, test_settings, store, Clock())
    post_set(store, tmp_path / "sets", ADA_LOGIN, worded("Posted after the start"))
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)

    first = screen(ada)["question"]["wording"]
    post_set(store, tmp_path / "sets", ADA_LOGIN, worded("Posted during the session"))

    assert first == "Posted after the start"
    assert screen(ada)["question"]["wording"] == "Posted after the start"


def test_after_a_restart_a_student_resumes_after_their_last_answer_on_their_set(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    post_set(store, tmp_path / "sets", ADA_LOGIN, worded("The first set"))
    before = start_eval(make_client, test_settings, store, Clock())
    before.change("Willow", "open")
    answer(before.student(ADA), 1)
    answer(before.student(ADA), 2)
    third = screen(before.student(ADA))["question"]["wording"]
    post_set(store, tmp_path / "sets", ADA_LOGIN, worded("A newer set"))

    restarted = start_eval(make_client, test_settings, store, Clock())
    refused_before_opening = answer(restarted.student(ADA), 3).status_code
    restarted.change("Willow", "open")
    resumed = screen(restarted.student(ADA))["question"]

    assert refused_before_opening == 409
    assert (resumed["number"], resumed["wording"]) == (3, third)


def test_with_no_answer_stored_a_restart_serves_the_newest_set(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    post_set(store, tmp_path / "sets", ADA_LOGIN, worded("The first set"))
    before = start_eval(make_client, test_settings, store, Clock())
    before.change("Willow", "open")
    post_set(store, tmp_path / "sets", ADA_LOGIN, worded("A newer set"))

    restarted = start_eval(make_client, test_settings, store, Clock())
    restarted.change("Willow", "open")

    assert screen(restarted.student(ADA))["question"]["wording"] == "A newer set"


def test_the_clock_counts_the_competencys_time_stops_while_paused_and_never_locks(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    clock = Clock()
    post_set(store, tmp_path / "sets", ADA_LOGIN, fixture_set(ADA_LOGIN))
    eval_ = start_eval(make_client, test_settings, store, clock)
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)

    screen(ada)
    clock.advance(60)
    spent = [screen(ada)["question"]["seconds_spent"]]
    eval_.change("Willow", "pause")
    clock.advance(600)
    eval_.change("Willow", "resume")
    spent.append(screen(ada)["question"]["seconds_spent"])
    clock.advance(30)
    spent.append(answer(ada, 1).json()["question"]["seconds_spent"])
    clock.advance(60 * 60)
    spent.append(screen(ada)["question"]["seconds_spent"])
    late = answer(ada, 2)

    assert spent == [60, 60, 90, 90 + 3600]
    assert late.status_code == 200


def test_the_break_comes_after_the_course_folders_competency_once_paused(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    clock = Clock()
    post_set(store, tmp_path / "sets", ADA_LOGIN, fixture_set(ADA_LOGIN))
    eval_ = start_eval(make_client, test_settings, store, clock)
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)

    reached = answer_until(ada, "C3")
    clock.advance(60)
    eval_.change("Willow", "pause", back_at="11:15")
    break_says = ada.get("/api/eval/session").json()
    clock.advance(600)
    eval_.change("Willow", "resume")
    after = screen(ada)

    assert DEMO_COURSE.course.eval is not None
    assert DEMO_COURSE.course.eval.break_after == "C2"
    assert reached == {"screen": "break-next", "question": None, "rules": None}
    assert (break_says["state"], break_says["back_at"]) == ("paused", "11:15")
    assert after["question"]["competency"] == "C3"
    assert after["question"]["seconds_spent"] == 0


def test_a_student_still_on_the_competency_before_the_break_when_paused_takes_it_then(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    clock = Clock()
    post_set(store, tmp_path / "sets", ADA_LOGIN, fixture_set(ADA_LOGIN))
    eval_ = start_eval(make_client, test_settings, store, clock)
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)

    on_c2 = answer_until(ada, "C2")
    clock.advance(60)
    eval_.change("Willow", "pause")
    clock.advance(600)
    eval_.change("Willow", "resume")
    clock.advance(60)
    after_c2 = answer_until(ada, "C3")

    assert on_c2["question"]["competency"] == "C2"
    assert after_c2["screen"] == "question"
    assert after_c2["question"]["competency"] == "C3"


def test_a_pause_before_the_competency_ahead_of_the_break_is_not_the_break(
    make_client: MakeClient,
    test_settings: Settings,
    store: InMemoryStore,
    tmp_path: Path,
) -> None:
    clock = Clock()
    post_set(store, tmp_path / "sets", ADA_LOGIN, fixture_set(ADA_LOGIN))
    eval_ = start_eval(make_client, test_settings, store, clock)
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)

    screen(ada)
    clock.advance(60)
    eval_.change("Willow", "pause")
    clock.advance(60)
    eval_.change("Willow", "resume")
    clock.advance(60)
    reached = answer_until(ada, "C3")

    assert reached == {"screen": "break-next", "question": None, "rules": None}


class RefusingStore(InMemoryStore):
    def send_eval_answer(
        self, student: Student, competency: str, answer: EvalAnswerPayload
    ) -> Any:
        raise StoreUnavailable("GitHub answered 502")


def test_when_the_store_refuses_the_student_stays_on_the_question(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    store = RefusingStore()
    post_set(store, tmp_path / "sets", ADA_LOGIN, fixture_set(ADA_LOGIN))
    eval_ = start_eval(make_client, test_settings, store, Clock())
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)

    refused = answer(ada, 1)

    assert refused.status_code == 503
    assert screen(ada)["question"]["number"] == 1


class BrokenStore(InMemoryStore):
    def send_eval_answer(
        self, student: Student, competency: str, answer: EvalAnswerPayload
    ) -> Any:
        raise RuntimeError("the Store broke")


class FakePostHog(posthog.Posthog):
    def __init__(self) -> None:
        super().__init__("fake-token", host="http://posthog.invalid", sync_mode=True)
        self.exceptions: list[dict[str, Any]] = []

    def capture(self, event: str, **kwargs: Any) -> str:
        self.exceptions.append(kwargs)
        return "captured"


def test_an_error_reaches_posthog_without_the_answers_text(
    test_settings: Settings, tmp_path: Path
) -> None:
    store = BrokenStore()
    post_set(store, tmp_path / "sets", ADA_LOGIN, fixture_set(ADA_LOGIN))
    sent_to = FakePostHog()
    app = create_app(
        settings=test_settings.model_copy(update={"instructor_github_id": 9001}),
        identity=FakeIdentity(),
        store=store,
        posthog_client=sent_to,
    )
    with TestClient(app, raise_server_exceptions=False) as instructor:
        instructor.get("/auth/login", params={"github_id": 9001})
        instructor.post("/api/instructor/groups/Willow/open")
        with TestClient(app, raise_server_exceptions=False) as ada:
            ada.get("/auth/login", params={"github_id": ADA})
            pass_the_rules_and_the_sample(ada)
            failed = answer(ada, 1, text="A secret answer", link="https://x.org/s")

    assert failed.status_code == 500
    assert len(sent_to.exceptions) == 1
    captured = json.dumps(sent_to.exceptions, default=str)
    assert "RuntimeError" in captured
    assert "A secret answer" not in captured
    assert "https://x.org/s" not in captured
