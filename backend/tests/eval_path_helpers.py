import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from conftest import MakeClient, sign_in
from courses_under_test import DEMO_COURSE
from fastapi.testclient import TestClient

from app.posting import QUESTION_SETS, post
from app.proposals import Proposals
from app.settings import Settings
from app.store import Store

INSTRUCTOR = 9001
ADA = 1001
GRACE = 1002
IDA_WITHOUT_A_SET = 1021
ROSTER = list(DEMO_COURSE.roster(DEMO_COURSE.roster_csv))
FIXTURE_SETS = Path(__file__).parent / "fixtures" / "question-sets"
START = datetime(2099, 4, 20, 9, 0)


def fixture_set(login: str) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(
        (FIXTURE_SETS / f"{login}.json").read_text(encoding="utf-8")
    )
    return loaded


def post_sets(store: Store, folder: Path = FIXTURE_SETS) -> None:
    assert post(folder, QUESTION_SETS, ROSTER, store).exit_code == 0


def post_set(store: Store, folder: Path, login: str, question_set: Any) -> None:
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.json"):
        old.unlink()
    (folder / f"{login}.json").write_text(json.dumps(question_set), encoding="utf-8")
    post_sets(store, folder)


@dataclass
class Clock:
    now: datetime = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: int) -> None:
        self.now += timedelta(seconds=seconds)


@dataclass
class Eval:
    instructor: TestClient
    clock: Clock
    students: dict[int, TestClient] = field(default_factory=dict)
    ready: set[int] = field(default_factory=set)

    def student(self, github_id: int, *, ready: bool = True) -> TestClient:
        if github_id not in self.students:
            client = TestClient(self.instructor.app)
            sign_in(client, github_id)
            self.students[github_id] = client
            if ready:
                self.ready.add(github_id)
                pass_the_rules_and_the_sample(client)
        return self.students[github_id]

    def change(self, group: str, what: str, back_at: str = "10:30") -> int:
        status: int = self.instructor.post(
            f"/api/instructor/groups/{group}/{what}",
            json={"back_at": back_at} if what == "pause" else None,
        ).status_code
        if what == "open":
            for github_id in self.ready:
                pass_the_rules_and_the_sample(self.students[github_id])
        return status


def pass_the_rules_and_the_sample(student: TestClient) -> None:
    for passed in ("rules", "sample"):
        student.post("/api/eval/passed", json={"screen": passed})


def start_eval(
    make_client: MakeClient,
    settings: Settings,
    store: Store,
    clock: Clock,
    proposals: Proposals | None = None,
) -> Eval:
    instructor = make_client(
        settings=settings.model_copy(update={"instructor_github_id": INSTRUCTOR}),
        store=store,
        clock=clock,
        proposals=proposals,
    )
    sign_in(instructor, INSTRUCTOR)
    return Eval(instructor, clock)


def screen(student: TestClient) -> dict[str, Any]:
    response = student.get("/api/eval/question")
    assert response.status_code == 200, response.text
    shown: dict[str, Any] = response.json()
    return shown


def answer(student: TestClient, number: int, **sent: Any) -> Any:
    return student.post(
        "/api/eval/answer", json={"number": number, "text": "My answer.", **sent}
    )


def choose(student: TestClient, choice: str) -> Any:
    return student.post("/api/eval/choice", json={"choice": choice})


def answer_until(student: TestClient, stop: str) -> dict[str, Any]:
    shown = screen(student)
    while shown["screen"] == "question" and shown["question"]["competency"] != stop:
        response = answer(student, shown["question"]["number"])
        assert response.status_code == 200, response.text
        shown = response.json()
    return shown


def answer_to_the_choice(
    eval_: Eval, student: TestClient, **sent: Any
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    shown: list[dict[str, Any]] = []
    current = screen(student)
    while current["screen"] in ("question", "break-next"):
        if current["screen"] == "break-next":
            eval_.change("Willow", "pause")
            eval_.change("Willow", "resume")
            current = screen(student)
        question = current["question"]
        shown.append(question)
        response = answer(
            student,
            question["number"],
            follow_up=question["asked"] == "follow-up",
            **sent,
        )
        assert response.status_code == 200, response.text
        current = response.json()
    return shown, current
