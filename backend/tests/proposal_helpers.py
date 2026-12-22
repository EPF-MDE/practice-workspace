from collections.abc import Callable, Sequence
from concurrent.futures import Executor, Future
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from courses_under_test import DEMO_COURSE
from eval_path_helpers import ROSTER, Clock, Eval, answer, fixture_set, screen
from fastapi.testclient import TestClient

from app.link_content import LinkContent, LinkReader
from app.proposals import (
    AnswerKey,
    ClaudeCode,
    FakeProposer,
    Proposals,
    Proposed,
    Proposer,
    ToPropose,
)
from app.roster import Student
from app.settings import Settings
from app.store import (
    DefocusPayload,
    EvalAnswerPayload,
    InMemoryStore,
    ProposalPayload,
    Store,
)

SCALE = DEMO_COURSE.course.scale
READING_DAY = DEMO_COURSE.course.calendar.reading_day_at
LEVELS = [level.id for level in SCALE.levels]
INTERVAL = 30
BY_LOGIN = {student.github_login: student for student in ROSTER}
TEXT = "My project names the evidence, and the test shows where it holds."
LINK = "https://github.com/ada-willow/lendly"


def proposer_settings(settings: Settings, **update: object) -> Settings:
    return settings.model_copy(
        update={"proposer_minimum_interval_seconds": INTERVAL, **update}
    )


@dataclass
class Call:
    at: datetime
    batch: list[ToPropose]

    @property
    def tokens(self) -> int:
        return sum(item.tokens for item in self.batch)


@dataclass
class Timed:
    proposer: Proposer
    clock: Clock
    calls: list[Call] = field(default_factory=list)

    def propose(self, batch: Sequence[ToPropose]) -> Proposed:
        self.calls.append(Call(self.clock(), list(batch)))
        return self.proposer.propose(batch)


@dataclass
class Recording:
    clock: Clock
    failing: int = 0
    dropping: set[AnswerKey] = field(default_factory=set)
    quoting: str | None = None
    calls: list[Call] = field(default_factory=list)

    def propose(self, batch: Sequence[ToPropose]) -> Proposed:
        self.calls.append(Call(self.clock(), list(batch)))
        if self.failing:
            self.failing -= 1
            raise RuntimeError("the provider answered 503")
        proposed = FakeProposer(LEVELS).propose(batch)
        answers = [a for a in proposed.answers if a.key not in self.dropping]
        self.dropping = set()
        if self.quoting is not None:
            answers = [replace(a, quote=self.quoting) for a in answers]
        return Proposed(answers, proposed.summaries)


@dataclass
class Links:
    contents: dict[str, LinkContent] = field(default_factory=dict)
    failing: set[str] = field(default_factory=set)
    asked: list[str] = field(default_factory=list)

    def read(self, link: str) -> LinkContent | None:
        self.asked.append(link)
        if link in self.failing:
            raise RuntimeError("the host answered 503")
        return self.contents.get(link)


class Reads(Executor):
    def __init__(self, at_once: bool = True):
        self.at_once = at_once
        self.held: list[tuple[Future[Any], Callable[[], Any]]] = []

    def submit(
        self, fn: Callable[..., Any], /, *args: Any, **kwargs: Any
    ) -> Future[Any]:
        future: Future[Any] = Future()
        self.held.append((future, lambda: fn(*args, **kwargs)))
        if self.at_once:
            self.finish()
        return future

    def finish(self) -> None:
        held, self.held = self.held, []
        for future, read in held:
            if not future.cancelled():
                future.set_result(read())


def proposals_on(
    store: Store,
    clock: Clock,
    proposer: Proposer | ClaudeCode | None,
    settings: Settings,
    links: LinkReader | None = None,
    reads: Executor | None = None,
) -> Proposals:
    return Proposals(
        store,
        lambda: ROSTER,
        proposer,
        SCALE,
        settings,
        clock,
        links,
        READING_DAY,
        reads or Reads(),
    )


def run(proposals: Proposals, clock: Clock, seconds: int) -> None:
    for _ in range(seconds):
        clock.advance(1)
        proposals.tick()


def walk(
    eval_: Eval,
    student: TestClient,
    proposals: Proposals,
    clock: Clock,
    meanwhile: Callable[[], object] = lambda: None,
) -> list[str]:
    responses = [student.get("/api/eval/session").text]
    current = screen(student)
    while current["screen"] != "end":
        if current["screen"] == "break-next":
            eval_.change("Willow", "pause")
            eval_.change("Willow", "resume")
        responses.append(student.get("/api/eval/question").text)
        current = screen(student)
        run(proposals, clock, 45)
        meanwhile()
        question = current["question"]
        sent = answer(
            student,
            question["number"],
            follow_up=question["asked"] == "follow-up",
            text=TEXT,
            link=LINK,
        )
        assert sent.status_code == 200, sent.text
        responses.append(sent.text)
        current = sent.json()
    return [r.replace(str(clock.now.year), "") for r in responses]


def proposals_of(store: Store, student: Student) -> list[ProposalPayload]:
    return [p.payload for p in store.record(student).all(ProposalPayload)]


def stored_answer(
    store: InMemoryStore,
    clock: Clock,
    login: str,
    question: int,
    text: str = "My answer.",
    defocus_seconds: int = 0,
    follow_up: bool = False,
    link: str | None = None,
) -> None:
    competency = next(
        q["competency"]
        for q in fixture_set(login)["questions"]
        if q["number"] == question
    )
    answer = EvalAnswerPayload(
        question_set_version=1,
        question=question,
        follow_up=follow_up,
        text=text,
        link=link,
        dont_know=not text,
        defocus=[DefocusPayload(seconds=defocus_seconds)] if defocus_seconds else [],
        shown_at=clock(),
        sent_at=clock(),
    )
    store.send_eval_answer(BY_LOGIN[login], competency, answer)
    clock.advance(1)
