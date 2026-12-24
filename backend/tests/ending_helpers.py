from typing import Any

from eval_path_helpers import answer, screen
from fastapi.testclient import TestClient


def ending(student: TestClient) -> dict[str, Any]:
    response = student.get("/api/eval/ending")
    assert response.status_code == 200, response.text
    shown: dict[str, Any] = response.json()
    return shown


def send_can_do(student: TestClient, number: int, i_can: str) -> Any:
    return student.post("/api/eval/can-do", json={"number": number, "i_can": i_can})


def answer_in_turn(student: TestClient, answers: list[dict[str, Any]]) -> None:
    for sent in answers:
        question = screen(student)["question"]
        response = answer(
            student,
            question["number"],
            follow_up=question["asked"] == "follow-up",
            **sent,
        )
        assert response.status_code == 200, response.text


def answered_questions(shown: dict[str, Any]) -> list[dict[str, Any]]:
    return [q for c in shown["competencies"] for q in c["answered"]]
