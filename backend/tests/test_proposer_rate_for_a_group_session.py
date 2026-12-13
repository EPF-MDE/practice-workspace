import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import pairwise

import pytest
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import START, Clock
from proposal_helpers import LEVELS, SCALE

from app.proposals import FakeProposer, Proposals, Proposed, ToPropose
from app.roster import Repository, Student
from app.settings import Settings
from app.store import (
    EvalAnswerPayload,
    EvalQuestionPayload,
    InMemoryStore,
    ProposalPayload,
    QuestionSetPayload,
    QuestionType,
)

INTERVAL_SECONDS = 35
TOKEN_BUDGET_PER_CALL = 60_000
WITHIN = timedelta(minutes=2)
GROUP = 20
SESSION = timedelta(hours=3)
CHARACTERS_PER_TOKEN = 4
AN_ANSWER = "x" * (1_400 * CHARACTERS_PER_TOKEN)
LINK_CONTENT = "y" * (3_000 * CHARACTERS_PER_TOKEN)
COMMON_PEAK = timedelta(minutes=5)
TYPES = (QuestionType.COMMON, QuestionType.SHOW, QuestionType.SHOW)
COMPETENCIES = ("C1", "C2", "C3")


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@dataclass
class Timed:
    clock: Clock
    calls: list[tuple[datetime, int]] = field(default_factory=list)

    def propose(self, batch: Sequence[ToPropose]) -> Proposed:
        self.calls.append((self.clock(), sum(item.tokens for item in batch)))
        return FakeProposer(LEVELS).propose(batch)


def a_question(number: int, competency: str, kind: QuestionType) -> EvalQuestionPayload:
    return EvalQuestionPayload(
        number=number,
        competency=competency,
        point=f"{competency}.a",
        type=kind,
        wording=f"Question {number}.",
        expectation={level: "Names the evidence." for level in LEVELS},
        follow_up="Show the line." if kind == QuestionType.SHOW else None,
        follow_up_fallback="In that link, show the line.",
    )


def a_question_set() -> QuestionSetPayload:
    questions = [
        a_question(len(TYPES) * index + offset + 1, competency, kind)
        for index, competency in enumerate(COMPETENCIES)
        for offset, kind in enumerate(TYPES)
    ]
    justifications = [
        a_question(10 + index, competency, QuestionType.JUSTIFICATION)
        for index, competency in enumerate(COMPETENCIES)
    ]
    changed = a_question(13, "C3", QuestionType.CHANGED_CONSTRAINT)
    return QuestionSetPayload(questions=[*questions, *justifications, changed])


@dataclass(frozen=True)
class ToSend:
    at: datetime
    student: Student
    competency: str
    answer: EvalAnswerPayload


def answers_of(student: Student, rng: random.Random) -> list[ToSend]:
    sent: list[ToSend] = []

    def send(at: datetime, number: int, competency: str, follow_up: bool) -> None:
        linked = follow_up or TYPES[(number - 1) % len(TYPES)] == QuestionType.SHOW
        text = AN_ANSWER + (LINK_CONTENT if linked and number < 10 else "")
        answer = EvalAnswerPayload(
            question_set_version=1,
            question=number,
            follow_up=follow_up,
            text=text,
            shown_at=at,
            sent_at=at,
        )
        sent.append(ToSend(at, student, competency, answer))

    for index, competency in enumerate(COMPETENCIES):
        start = START + index * timedelta(hours=1)
        common = start + timedelta(minutes=10, seconds=rng.randrange(300))
        send(common, len(TYPES) * index + 1, competency, False)
        steps = sorted(rng.randrange(15 * 60, 55 * 60) for _ in range(5))
        moments = [start + timedelta(seconds=s) for s in steps]
        first_show = len(TYPES) * index + 2
        for show, number in enumerate((first_show, first_show + 1)):
            send(moments[2 * show], number, competency, False)
            send(moments[2 * show + 1], number, competency, True)
        send(moments[4], 10 + index, competency, False)
    send(START + SESSION - timedelta(minutes=rng.randrange(2, 10)), 13, "C3", False)
    return sent


def test_a_group_of_20_over_3_hours_keeps_the_interval_and_the_budget(
    test_settings: Settings,
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    students = [
        Student(5000 + n, f"student-{n}", f"Student {n}", "Willow", Repository(""))
        for n in range(GROUP)
    ]
    for student in students:
        store.send_question_set(student, a_question_set())
    rng = random.Random(20)
    to_send = sorted(
        (a for s in students for a in answers_of(s, rng)), key=lambda a: a.at
    )
    proposer = Timed(clock)
    settings = test_settings.model_copy(
        update={
            "proposer_minimum_interval_seconds": INTERVAL_SECONDS,
            "proposer_token_budget_per_call": TOKEN_BUDGET_PER_CALL,
        }
    )
    proposals = Proposals(store, lambda: students, proposer, SCALE, settings, clock)

    waiting = list(to_send)
    while clock.now < START + SESSION + timedelta(minutes=10):
        while waiting and waiting[0].at <= clock.now:
            sending = waiting.pop(0)
            entry = store.send_eval_answer(
                sending.student, sending.competency, sending.answer
            )
            proposals.queue(sending.student, entry)
        proposals.tick()
        clock.advance(1)

    with_link_content = [a for a in to_send if LINK_CONTENT in a.answer.text]
    assert (len(to_send), len(with_link_content)) == (380, 240)
    commons = [a.at for a in to_send if a.answer.question == 1]
    assert max(commons) - min(commons) <= COMMON_PEAK
    gaps = [b - a for (a, _), (b, _) in pairwise(proposer.calls)]
    assert min(gaps) >= timedelta(seconds=INTERVAL_SECONDS)
    assert max(tokens for _, tokens in proposer.calls) <= TOKEN_BUDGET_PER_CALL
    late = []
    for student in students:
        record = store.record(student)
        answered = {
            (a.payload.question, a.payload.follow_up): a.at
            for a in record.all(EvalAnswerPayload)
        }
        proposed = {
            (p.payload.question, p.payload.follow_up): p.at
            for p in record.all(ProposalPayload)
        }
        assert proposed.keys() == answered.keys()
        late += [proposed[k] - answered[k] for k in answered]
    assert max(late) <= WITHIN, max(late)
