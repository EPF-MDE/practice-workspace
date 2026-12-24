from pathlib import Path
from typing import Any

import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from desk_helpers import detail_of, note
from ending_helpers import send_can_do
from eval_path_helpers import (
    ADA,
    Clock,
    answer,
    pass_the_rules_and_the_sample,
    post_set,
    screen,
    start_eval,
)
from proposal_helpers import (
    BY_LOGIN,
    Recording,
    proposals_of,
    proposals_on,
    run,
)
from solo_session_helpers import ON_THE_DAY, allow, back, start, take_break

from app.settings import Settings
from app.store import InMemoryStore

LINK = "https://github.com/ada-willow/lendly"
FULLEST_EVAL_ANSWERS = 18
DESK_NOTES = 1
CAN_DOS = 1
AT_MOST_PER_STUDENT = 38
SOLO_SESSION_WRITES = 4
AT_MOST_IN_A_SOLO_SESSION = 42
GROUP_OF_20 = 20


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def question(number: int, competency: str, point: str, kind: str) -> dict[str, Any]:
    return {
        "number": number,
        "competency": competency,
        "point": point,
        "type": kind,
        "wording": f"Question {number}.",
        "expectation": {"done": "Shows it.", "not-yet": "Says what is missing."},
        "follow_up": "In the link you gave, show the line that does it.",
        "follow_up_fallback": "In the link you just gave, show the line.",
    }


def the_fullest_set() -> dict[str, Any]:
    kinds = ("common", "show", "show", "justification")
    points = {
        "C1": ("C1.b", "C1.a", "C1.c", "C1.b"),
        "C2": ("C2.a", "C2.b", "C2.c", "C2.a"),
        "C3": ("C3.b", "C3.a", "C3.c", "C3.b"),
    }
    questions = [
        question(4 * c + i + 1, competency, point, kind)
        for c, (competency, of_it) in enumerate(points.items())
        for i, (point, kind) in enumerate(zip(of_it, kinds, strict=True))
    ]
    return {"questions": questions}


def test_the_fullest_eval_and_a_desk_note_make_at_most_38_writes_and_polling_none(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    clock = Clock()
    store = InMemoryStore(clock=clock)
    post_set(store, tmp_path / "sets", "ada-willow", the_fullest_set())
    proposals = proposals_on(store, clock, Recording(clock), test_settings)
    eval_ = start_eval(make_client, test_settings, store, clock, proposals)
    eval_.change("Willow", "open")
    ada = eval_.student(ADA)
    before = store.writes

    current = screen(ada)
    while current["screen"] != "end":
        if current["screen"] == "break-next":
            eval_.change("Willow", "pause")
            eval_.change("Willow", "resume")
            current = screen(ada)
            continue
        run(proposals, clock, 45)
        polled = eval_.instructor.get("/api/instructor/groups/Willow/dashboard")
        assert polled.status_code == 200, polled.text
        detail_of(eval_.instructor, ADA)
        shown = current["question"]
        sent = answer(
            ada,
            shown["number"],
            follow_up=shown["asked"] == "follow-up",
            link=LINK,
        )
        assert sent.status_code == 200, sent.text
        current = sent.json()
    assert note(eval_.instructor, ADA, 2, follow_up=True).status_code == 200
    assert send_can_do(ada, 2, "size a queue").status_code == 200
    run(proposals, clock, 600)

    writes = store.writes - before
    assert len(proposals_of(store, BY_LOGIN["ada-willow"])) == FULLEST_EVAL_ANSWERS
    assert writes == 2 * FULLEST_EVAL_ANSWERS + DESK_NOTES + CAN_DOS
    assert writes <= AT_MOST_PER_STUDENT
    assert GROUP_OF_20 * writes <= 760


def test_the_fullest_eval_in_a_solo_session_beside_a_group_makes_at_most_42_writes(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    clock = Clock(ON_THE_DAY)
    store = InMemoryStore(clock=clock)
    post_set(store, tmp_path / "sets", "ada-willow", the_fullest_set())
    proposals = proposals_on(store, clock, Recording(clock), test_settings)
    eval_ = start_eval(make_client, test_settings, store, clock, proposals)
    eval_.change("Willow", "open")
    before = store.writes

    allow(eval_, ADA)
    ada = eval_.student(ADA, ready=False)
    assert start(ada).status_code == start(ada).status_code == 200
    pass_the_rules_and_the_sample(ada)
    current = screen(ada)
    while current["screen"] != "end":
        if current["screen"] == "break-offered":
            assert take_break(ada).status_code == 200
            assert back(ada).status_code == 200
            current = screen(ada)
            continue
        run(proposals, clock, 45)
        polled = eval_.instructor.get("/api/instructor/groups/Willow/dashboard")
        assert polled.status_code == 200, polled.text
        shown = current["question"]
        sent = answer(
            ada, shown["number"], follow_up=shown["asked"] == "follow-up", link=LINK
        )
        assert sent.status_code == 200, sent.text
        current = sent.json()
    assert note(eval_.instructor, ADA, 2, follow_up=True).status_code == 200
    assert send_can_do(ada, 2, "size a queue").status_code == 200
    run(proposals, clock, 600)

    writes = store.writes - before
    assert writes == (
        2 * FULLEST_EVAL_ANSWERS + DESK_NOTES + CAN_DOS + SOLO_SESSION_WRITES
    )
    assert writes <= AT_MOST_IN_A_SOLO_SESSION
    assert GROUP_OF_20 * AT_MOST_PER_STUDENT + writes <= 802
