import json
from pathlib import Path
from typing import Any

from conftest import MakeClient
from eval_path_helpers import (
    ADA,
    FIXTURE_SETS,
    ROSTER,
    Clock,
    Eval,
    answer,
    fixture_set,
    post_set,
    post_sets,
    start_eval,
)

from app.settings import Settings
from app.store import Store

MARGARET = 1011
ALAN = 1041
JOAN = 1043
NAMES = {
    ADA: "Ada Lovelace",
    MARGARET: "Margaret Hamilton",
    ALAN: "Alan Turing",
    JOAN: "Joan Clarke",
}

JUSTIFIED = {"yes": "Gives the reason.", "not-yet": "Gives no reason."}


def open_on(
    make_client: MakeClient,
    settings: Settings,
    store: Store,
    folder: Path,
    **first_question: Any,
) -> Eval:
    held = fixture_set("ada-willow")
    held["questions"][0] |= first_question
    post_set(store, folder, "ada-willow", held)
    eval_ = open_willow(make_client, settings, store)
    sent(eval_, ADA, 1)
    return eval_


def open_willow_with_a_set_each(
    make_client: MakeClient, settings: Settings, store: Store, folder: Path
) -> Eval:
    folder.mkdir()
    held = json.loads((FIXTURE_SETS / "ada-willow.json").read_text(encoding="utf-8"))
    for student in ROSTER:
        if student.group == "Willow":
            (folder / f"{student.github_login}.json").write_text(
                json.dumps(held), encoding="utf-8"
            )
    post_sets(store, folder)
    return open_willow(make_client, settings, store)


def open_willow(make_client: MakeClient, settings: Settings, store: Store) -> Eval:
    eval_ = start_eval(make_client, settings, store, Clock())
    assert eval_.change("Willow", "open") == 200
    return eval_


def sent(eval_: Eval, github_id: int, *questions: int, **fields: Any) -> None:
    for question in questions:
        eval_.clock.advance(60)
        response = answer(eval_.student(github_id), question, **fields)
        assert response.status_code == 200, response.text


def call_list(eval_: Eval) -> dict[str, Any]:
    response = eval_.instructor.get("/api/instructor/groups/Willow/dashboard")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()["call_list"]
    return found


def to_call(eval_: Eval) -> list[tuple[str, str, int | None]]:
    return [
        (
            called["name"],
            called["call"]["reason"],
            called["call"]["point"] and called["call"]["point"]["question"],
        )
        for called in call_list(eval_)["to_call"]
    ]


def mark_at_the_desk(eval_: Eval, github_id: int, at: bool) -> None:
    response = eval_.instructor.put(
        f"/api/instructor/students/{github_id}/at-the-desk", json={"at_the_desk": at}
    )
    assert response.status_code == 200, response.text
