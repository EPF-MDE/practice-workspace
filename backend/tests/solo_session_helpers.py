from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from eval_path_helpers import Eval, pass_the_rules_and_the_sample
from fastapi.testclient import TestClient

PARIS = ZoneInfo("Europe/Paris")
ON_THE_DAY = datetime(2099, 4, 20, 14, 0, tzinfo=PARIS)
THE_DAY_BEFORE = datetime(2099, 4, 19, 23, 59, tzinfo=PARIS)
SECONDS_TO_MIDNIGHT = 10 * 60 * 60


def allow(eval_: Eval, github_id: int) -> Any:
    response = eval_.instructor.post(
        f"/api/instructor/students/{github_id}/solo-session"
    )
    assert response.status_code == 200, response.text
    return response.json()


def start(student: TestClient) -> Any:
    return student.post("/api/eval/solo-session")


def started(eval_: Eval, github_id: int) -> TestClient:
    allow(eval_, github_id)
    student = eval_.student(github_id, ready=False)
    response = start(student)
    assert response.status_code == 200, response.text
    pass_the_rules_and_the_sample(student)
    return student


def session(student: TestClient) -> Any:
    response = student.get("/api/eval/session")
    assert response.status_code == 200, response.text
    return response.json()


def take_break(student: TestClient) -> Any:
    return student.post("/api/eval/solo-session/break")


def back(student: TestClient) -> Any:
    return student.post("/api/eval/solo-session/back")


def carry_on(student: TestClient) -> Any:
    return student.post("/api/eval/passed", json={"screen": "break-offered"})
