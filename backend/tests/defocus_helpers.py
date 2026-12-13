from typing import Any

from fastapi.testclient import TestClient

THIS_PAGE = "this-page"


def beat(student: TestClient, from_last: bool = False, page: str = THIS_PAGE) -> Any:
    response = student.post(
        "/api/eval/heartbeat", json={"from_last_heartbeat": from_last, "page": page}
    )
    assert response.status_code == 200, response.text
    return response.json()


def came_back(student: TestClient, seconds: int, page: str = THIS_PAGE) -> Any:
    response = student.post(
        "/api/eval/defocus", json={"seconds": seconds, "page": page}
    )
    assert response.status_code == 200, response.text
    return response.json()


def because(student: TestClient, reason: str, page: str = THIS_PAGE) -> Any:
    return student.post(
        "/api/eval/defocus/reason", json={"reason": reason, "page": page}
    )
