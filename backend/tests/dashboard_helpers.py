from datetime import datetime
from typing import Any

from courses_under_test import DEMO_COURSE
from eval_path_helpers import ROSTER, Eval, choose
from fastapi.testclient import TestClient

from app.roster import Repository, Student
from app.store import (
    EvalAnswerPayload,
    EvidenceRecordPayload,
    ProposalPayload,
    ReadingToFreeze,
    Store,
)


def student(github_id: int) -> Student:
    return next(s for s in ROSTER if s.github_id == github_id)


def rows(instructor: TestClient, group: str = "Willow") -> dict[str, dict[str, Any]]:
    response = instructor.get(f"/api/instructor/groups/{group}/dashboard")
    assert response.status_code == 200, response.text
    return {row["github_login"]: row for row in response.json()["rows"]}


def points(row: dict[str, Any]) -> dict[int, dict[str, Any]]:
    return {point["question"]: point for point in row["points"]}


def propose(
    store: Store,
    github_id: int,
    competency: str,
    question: int,
    follow_up: bool = False,
    **fields: Any,
) -> None:
    store.send_proposal(
        student(github_id),
        competency,
        ProposalPayload.model_validate(
            {
                "question_set_version": 1,
                "question": question,
                "follow_up": follow_up,
                "by": "AI",
                "quote": "My answer.",
                "summary": "Answers to the point.",
            }
            | fields
        ),
    )


def answer_follow_up(
    store: Store, github_id: int, competency: str, question: int, at: datetime
) -> None:
    store.send_eval_answer(
        student(github_id),
        competency,
        EvalAnswerPayload(
            question_set_version=1,
            question=question,
            follow_up=True,
            text="Line 12.",
            shown_at=at,
            sent_at=at,
        ),
    )


def keep_record(
    store: Store, github_id: int, standing: str, levels: dict[str, str]
) -> None:
    by_competency: dict[str, list[dict[str, str]]] = {}
    for point, level in levels.items():
        by_competency.setdefault(point.split(".")[0], []).append(
            {
                "point": point,
                "level": level,
                "reason": "A pull request",
                "verification": "proven",
            }
        )
    store.send_evidence_record(
        student(github_id),
        EvidenceRecordPayload.model_validate(
            {
                "standing": standing,
                "competencies": [
                    {
                        "competency": competency,
                        "points": points,
                        "provisional_band": "Basic",
                    }
                    for competency, points in by_competency.items()
                ],
            }
        ),
        [
            ReadingToFreeze(
                Repository(f"{student(github_id).github_login}/lendly"), b"{}"
            )
        ],
    )


def label(level: str) -> str:
    return DEMO_COURSE.course.scale.label(level)


def answer_to_the_end(eval_: Eval, github_id: int, group: str) -> None:
    client = eval_.student(github_id)
    shown = client.get("/api/eval/question").json()
    while shown["screen"] in ("question", "break-next"):
        if shown["screen"] == "break-next":
            eval_.change(group, "pause")
            eval_.change(group, "resume")
            shown = client.get("/api/eval/question").json()
            continue
        sent = client.post(
            "/api/eval/answer",
            json={"number": shown["question"]["number"], "text": "My answer."},
        )
        assert sent.status_code == 200, sent.text
        shown = sent.json()
    if shown["screen"] == "changed-constraint-or-finish":
        chosen = choose(client, "finish")
        assert chosen.status_code == 200, chosen.text
