import json
from collections.abc import Callable
from concurrent.futures import Executor
from dataclasses import dataclass, field
from typing import Any, cast

import httpx
from conftest import MakeClient
from dashboard_helpers import points, rows
from desk_helpers import answered, detail_of
from eval_path_helpers import Clock, Eval, answer, post_sets, screen, start_eval
from fastapi import FastAPI
from fastapi.testclient import TestClient
from proposal_helpers import LEVELS, proposals_on, run

from app.link_content import LinkReader
from app.proposals import Proposals, proposer_for
from app.settings import Settings
from app.store import InMemoryStore, Store

KEY = "a-fictional-key"
BATCHES = "/api/proposals/batches"
LOWEST, TOP = LEVELS[0], LEVELS[-1]
SUMMARY = "Names the evidence.\nSays where it shows."


def keyed(settings: Settings, **update: object) -> Settings:
    return settings.model_copy(update={"proposals_key": KEY, **update})


def a_reply(document: dict[str, Any], **by_answer: dict[str, Any]) -> str:
    proposals = [
        {
            "answer": sent["id"],
            "level": None if sent["takes_a_verdict"] else TOP,
            "verdict": "yes" if sent["takes_a_verdict"] else None,
            "quote": None,
            "certainty": 1,
            "link_read": False,
        }
        | by_answer.get(sent["id"], {})
        for sent in document["answers"]
    ]
    students = dict.fromkeys(sent["student"] for sent in document["answers"])
    return json.dumps(
        {
            "proposals": proposals,
            "summaries": [{"student": s, "summary": SUMMARY} for s in students],
        }
    )


class Machine:
    def __init__(self, instance: TestClient, key: str = KEY) -> None:
        self._client = TestClient(
            instance.app, headers={"Authorization": f"Bearer {key}"}
        )

    def ask(self) -> httpx.Response:
        response: httpx.Response = self._client.post(BATCHES)
        return response

    def hand_back(self, batch_id: str, text: str | bytes) -> httpx.Response:
        response: httpx.Response = self._client.post(
            f"{BATCHES}/{batch_id}/reply", content=text
        )
        return response

    def take(self) -> dict[str, Any]:
        response = self.ask()
        assert response.status_code == 200, response.text
        batch: dict[str, Any] = response.json()
        return batch

    def reply(self, batch: dict[str, Any], **by_answer: dict[str, Any]) -> int:
        response = self.hand_back(batch["id"], a_reply(batch["document"], **by_answer))
        assert response.status_code == 200, response.text
        kept: int = response.json()["kept"]
        return kept

    def work(self) -> None:
        response = self.ask()
        if response.status_code == 200:
            self.reply(response.json())

    def has_nothing_to_read(self) -> bool:
        return self.ask().status_code == 204


def texts(batch: dict[str, Any]) -> list[str]:
    return [sent["answer"] for sent in batch["document"]["answers"]]


@dataclass
class OnTheDay:
    eval_: Eval
    proposals: Proposals
    store: Store
    clock: Clock
    machine: Machine = field(init=False)

    def __post_init__(self) -> None:
        self.machine = Machine(self.eval_.instructor)

    def pass_time(self, seconds: int) -> None:
        run(self.proposals, self.clock, seconds)

    def send(self, github_id: int, *sent: str, **with_it: Any) -> None:
        student = self.eval_.student(github_id)
        for text in sent:
            number = screen(student)["question"]["number"]
            response = answer(student, number, text=text, **with_it)
            assert response.status_code == 200, response.text
            self.clock.advance(1)

    def point(self, login: str, question: int) -> dict[str, Any]:
        return points(rows(self.eval_.instructor)[login])[question]

    def proposal(self, github_id: int, question: int) -> dict[str, Any] | None:
        detail = detail_of(self.eval_.instructor, github_id)
        found: dict[str, Any] | None = answered(detail)[question]["answer"]["proposal"]
        return found


def on_the_day(
    make_client: MakeClient,
    settings: Settings,
    clock: Clock,
    store: Store | None = None,
    links: LinkReader | None = None,
    reads: Executor | None = None,
    post: Callable[[Store], None] = post_sets,
) -> OnTheDay:
    if store is None:
        store = InMemoryStore(clock=clock)
        post(store)
    proposals = (
        None
        if links is None
        else proposals_on(
            store, clock, proposer_for(settings, LEVELS), settings, links, reads
        )
    )
    eval_ = start_eval(make_client, settings, store, clock, proposals)
    assert eval_.change("Willow", "open") == 200
    instance = cast(FastAPI, eval_.instructor.app)
    day = OnTheDay(eval_, instance.state.proposals, store, clock)
    day.pass_time(1)
    return day
