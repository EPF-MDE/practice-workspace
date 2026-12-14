from typing import Any

from fastapi.testclient import TestClient


def detail_of(
    client: TestClient, github_id: int, group: str = "Willow"
) -> dict[str, Any]:
    response = client.get(f"/api/instructor/groups/{group}/students/{github_id}")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def answered(detail: dict[str, Any]) -> dict[int, dict[str, Any]]:
    return {a["point"]["question"]: a for a in detail["answers"]}


def note(
    client: TestClient,
    github_id: int,
    question: int,
    group: str = "Willow",
    **fields: Any,
) -> Any:
    return client.post(
        f"/api/instructor/groups/{group}/students/{github_id}/desk-notes",
        json={
            "question": question,
            "asked": "Which step would you check first?",
            "settled_by": "Checked the queue's length: understood.",
        }
        | fields,
    )
