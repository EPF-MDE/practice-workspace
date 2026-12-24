from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fake_github import FakeGitHub

from app.store import (
    MAX_SEND_CHARS,
    CanDoPayload,
    DeskNotePayload,
    EvalAnswerPayload,
    EvalQuestionPayload,
    GitHubStore,
    Kind,
    NotInTheQuestionSet,
    NotWhatItsQuestionAsks,
    ProposalPayload,
    QuestionPayload,
    QuestionSetPayload,
    QuestionType,
    SendTooLarge,
    Store,
    Verdict,
)

from .conftest import (
    ADA_OF_WILLOW,
    ANSWERED,
    GRACE_OF_CEDAR,
    SENDS,
    SHOWN,
    github_store,
    question_set,
)

EVAL_KINDS = [
    Kind.QUESTION_SET,
    Kind.EVAL_ANSWER,
    Kind.PROPOSAL,
    Kind.DESK_NOTE,
    Kind.CAN_DO,
]


def _wordings(payload: QuestionSetPayload) -> list[str]:
    return [q.wording for q in payload.questions]


def test_a_newer_question_set_supersedes_the_older_whole_and_each_reads_by_version(
    store: Store,
) -> None:
    store.send_question_set(ADA_OF_WILLOW, question_set("First wording"))
    newer = QuestionSetPayload(questions=question_set("Second wording").questions[:1])
    store.send_question_set(ADA_OF_WILLOW, newer)

    record = store.record(ADA_OF_WILLOW)

    latest = record.question_set()
    first = record.question_set(1)
    assert latest is not None
    assert first is not None
    assert (latest.version, _wordings(latest.payload)) == (2, ["Second wording"])
    assert record.question_set(2) == latest
    assert (first.version, _wordings(first.payload)) == (
        1,
        ["First wording", "Show where you retry, côté file"],
    )
    assert record.question_set(3) is None


def test_a_record_has_no_question_set_before_one_is_sent(store: Store) -> None:
    assert store.record(ADA_OF_WILLOW).question_set() is None


def test_a_question_set_too_large_for_one_entry_is_refused_and_stores_nothing(
    store: Store,
) -> None:
    store.send_question_set(ADA_OF_WILLOW, question_set())
    too_large = QuestionSetPayload(
        questions=[
            EvalQuestionPayload(
                number=n,
                competency="C1",
                point="C1.a",
                type=QuestionType.COURSE_MATERIAL,
                wording="w" * 2_000,
                expectation={"done": "e" * 2_000},
            )
            for n in range(MAX_SEND_CHARS // 4_000 + 1)
        ]
    )

    with pytest.raises(SendTooLarge):
        store.send_question_set(ADA_OF_WILLOW, too_large)

    record = store.record(ADA_OF_WILLOW)
    assert len(record.entries) == 1
    latest = record.question_set()
    assert latest is not None
    assert latest.version == 1


def test_a_proposal_holds_a_level_or_a_verdict_never_both_nor_neither() -> None:
    about = {
        "by": "AI",
        "question_set_version": 1,
        "question": 1,
        "point": "C1.b",
        "summary": "s",
        "quote_dropped": True,
    }

    with pytest.raises(ValueError, match="a level of the Scale or a verdict"):
        ProposalPayload.model_validate(about)
    with pytest.raises(ValueError, match="a level of the Scale or a verdict"):
        ProposalPayload.model_validate(about | {"level": "done", "verdict": "yes"})
    assert ProposalPayload.model_validate(about | {"verdict": "yes"}).verdict == (
        Verdict.YES
    )


def test_a_proposal_not_marked_as_ais_is_refused() -> None:
    marked = ProposalPayload.model_validate(
        {"by": "AI", "question_set_version": 1, "question": 1, "summary": "s"}
        | {"point": "C1.b", "level": "done", "quote": "q"}
    )

    assert marked.stored()["by"] == "AI"
    with pytest.raises(ValueError):
        ProposalPayload.model_validate(marked.stored() | {"by": "the-instructor"})
    with pytest.raises(ValueError):
        ProposalPayload.model_validate(
            {k: v for k, v in marked.stored().items() if k != "by"}
        )


def test_a_proposal_holds_a_quote_or_says_it_was_dropped_but_not_both() -> None:
    about = {
        "by": "AI",
        "question_set_version": 1,
        "question": 1,
        "point": "C1.b",
        "summary": "s",
        "level": "done",
    }

    with pytest.raises(ValueError, match="a quote or says it was dropped"):
        ProposalPayload.model_validate(about)
    with pytest.raises(ValueError, match="a quote or says it was dropped"):
        ProposalPayload.model_validate(about | {"quote": "q", "quote_dropped": True})
    assert ProposalPayload.model_validate(about | {"quote": "q"}).quote == "q"


_SHOWN_AND_SENT = {
    "question_set_version": 1,
    "question": 1,
    "shown_at": SHOWN,
    "sent_at": ANSWERED,
}


@pytest.mark.parametrize(
    "answer",
    [
        {"dont_know": True, "text": "A queue"},
        {"dont_know": True, "link": "https://github.com/ada/bakery/pull/3"},
        {"dont_know": False},
        {"dont_know": False, "text": "  \n", "link": "https://github.com/a/b"},
    ],
)
def test_an_eval_answer_is_a_text_or_i_dont_know_never_both_nor_neither(
    answer: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        EvalAnswerPayload.model_validate(_SHOWN_AND_SENT | answer)


def test_i_dont_know_reads_back_as_an_empty_answer_with_its_defocus(
    store: Store,
) -> None:
    store.send_question_set(ADA_OF_WILLOW, question_set())
    sent = EvalAnswerPayload.model_validate(
        _SHOWN_AND_SENT
        | {"dont_know": True, "defocus": [{"seconds": 40, "reason": "a call"}]}
    )

    store.send_eval_answer(ADA_OF_WILLOW, "C1", sent)

    read = store.record(ADA_OF_WILLOW).latest(EvalAnswerPayload, "C1")
    assert read is not None
    assert read.payload == sent
    assert (read.payload.text, read.payload.link) == ("", None)


@pytest.mark.parametrize(
    ("competency", "version", "question"),
    [("C2", 1, 2), ("C1", 1, 3), ("C1", 2, 2)],
    ids=["another-competency", "no-such-question", "no-such-set"],
)
def test_an_eval_entry_whose_competency_is_not_its_questions_is_refused(
    store: Store, competency: str, version: int, question: int
) -> None:
    store.send_question_set(ADA_OF_WILLOW, question_set())
    about = {"question_set_version": version, "question": question}

    with pytest.raises(NotInTheQuestionSet):
        store.send_eval_answer(
            ADA_OF_WILLOW,
            competency,
            EvalAnswerPayload.model_validate(_SHOWN_AND_SENT | about | {"text": "t"}),
        )
    with pytest.raises(NotInTheQuestionSet):
        store.send_proposal(
            ADA_OF_WILLOW,
            competency,
            ProposalPayload.model_validate(
                about
                | {"by": "AI", "point": "C1.a", "level": "done"}
                | {"quote": "q", "summary": "s"}
            ),
        )
    with pytest.raises(NotInTheQuestionSet):
        store.send_desk_note(
            ADA_OF_WILLOW,
            competency,
            DeskNotePayload.model_validate(about | {"asked": "a", "settled_by": "s"}),
        )
    with pytest.raises(NotInTheQuestionSet):
        store.send_can_do(
            ADA_OF_WILLOW,
            competency,
            CanDoPayload.model_validate(about | {"i_can": "size a queue"}),
        )

    assert [e.kind for e in store.record(ADA_OF_WILLOW).entries] == [Kind.QUESTION_SET]


@pytest.mark.parametrize("i_can", ["", " \n"])
def test_a_can_do_without_its_sentence_is_refused(i_can: str) -> None:
    with pytest.raises(ValueError):
        CanDoPayload(question_set_version=1, question=1, i_can=i_can)


def _with_a_justification(questions: QuestionSetPayload) -> QuestionSetPayload:
    justify = EvalQuestionPayload(
        number=3,
        competency="C1",
        point="C1.b",
        type=QuestionType.JUSTIFICATION,
        wording="Why is the retry yours?",
        expectation={},
    )
    return QuestionSetPayload(questions=[*questions.questions, justify])


def _proposal(question: int, point: str, said: dict[str, str]) -> ProposalPayload:
    return ProposalPayload.model_validate(
        {"by": "AI", "question_set_version": 1, "question": question}
        | {"point": point, "quote": "q", "summary": "s"}
        | said
    )


def test_a_proposal_gives_a_verdict_on_a_justification_and_a_level_elsewhere(
    store: Store,
) -> None:
    store.send_question_set(ADA_OF_WILLOW, _with_a_justification(question_set()))

    store.send_proposal(
        ADA_OF_WILLOW, "C1", _proposal(3, "C1.b", {"verdict": "not-yet"})
    )
    store.send_proposal(ADA_OF_WILLOW, "C1", _proposal(2, "C1.a", {"level": "done"}))

    verdicts = [
        (e.payload.question, e.payload.verdict, e.payload.level)
        for e in store.record(ADA_OF_WILLOW).history(ProposalPayload, "C1")
    ]
    assert verdicts == [(3, Verdict.NOT_YET, None), (2, None, "done")]


@pytest.mark.parametrize(
    ("question", "point", "said"),
    [
        (3, "C1.b", {"level": "done"}),
        (2, "C1.a", {"verdict": "yes"}),
        (2, "C1.b", {"level": "done"}),
    ],
    ids=["level-on-a-justification", "verdict-on-a-show", "another-point"],
)
def test_a_proposal_unlike_its_question_is_refused(
    store: Store, question: int, point: str, said: dict[str, str]
) -> None:
    store.send_question_set(ADA_OF_WILLOW, _with_a_justification(question_set()))

    with pytest.raises(NotWhatItsQuestionAsks):
        store.send_proposal(ADA_OF_WILLOW, "C1", _proposal(question, point, said))

    assert [e.kind for e in store.record(ADA_OF_WILLOW).entries] == [Kind.QUESTION_SET]


def test_the_eval_entries_are_the_same_after_a_restart(github: FakeGitHub) -> None:
    before = github_store(github)
    for kind in EVAL_KINDS:
        SENDS[kind](before, ADA_OF_WILLOW)
    before.send_question_set(ADA_OF_WILLOW, question_set("Regenerated"))

    after = github_store(github).record(ADA_OF_WILLOW)

    assert after == before.record(ADA_OF_WILLOW)
    assert [e.kind for e in after.entries] == [*EVAL_KINDS, Kind.QUESTION_SET]
    newest = after.question_set()
    assert newest is not None
    assert newest.version == 2


def test_an_entry_another_process_wrote_is_seen_once_the_record_is_read_again(
    github: FakeGitHub,
) -> None:
    instance = github_store(github)
    instance.send_question(ADA_OF_WILLOW, "C1", "read-the-chain", "Why?")
    assert instance.record(GRACE_OF_CEDAR).question_set() is None
    command = github_store(github)
    command.send_question_set(ADA_OF_WILLOW, question_set("From the command"))
    command.send_question_set(GRACE_OF_CEDAR, question_set("Grace's"))
    assert instance.record(ADA_OF_WILLOW).question_set() is None

    ada, grace = instance.read_again([ADA_OF_WILLOW, GRACE_OF_CEDAR])

    for record, wording in ((ada, "From the command"), (grace, "Grace's")):
        latest = record.question_set()
        assert latest is not None
        assert _wordings(latest.payload)[0] == wording
    assert instance.record(ADA_OF_WILLOW) == ada
    assert instance.record(GRACE_OF_CEDAR) == grace
    assert [e.kind for e in ada.entries] == [Kind.QUESTION, Kind.QUESTION_SET]


def test_reading_again_while_the_same_student_sends_loses_nothing(
    store: Store,
) -> None:
    def send(n: int) -> None:
        store.send_question(ADA_OF_WILLOW, "C1", "read-the-chain", f"q{n}")

    def read_again(n: int) -> None:
        store.read_again([ADA_OF_WILLOW])

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: (send if n % 2 else read_again)(n), range(40)))

    questions = store.record(ADA_OF_WILLOW).all(QuestionPayload)
    assert sorted(q.version for q in questions) == list(range(1, 21))
    assert store.read_again([ADA_OF_WILLOW])[0] == store.record(ADA_OF_WILLOW)


def test_a_send_that_arrives_while_github_answers_the_read_again_is_kept(
    github: FakeGitHub,
) -> None:
    sender: list[threading.Thread] = []

    def send_meanwhile(request: httpx.Request) -> httpx.Response:
        response = github.handle(request)
        if request.url.path.endswith("/issues/comments") and not sender:
            sender.append(
                threading.Thread(
                    target=store.send_question,
                    args=(ADA_OF_WILLOW, "C1", "read-the-chain", "Meanwhile?"),
                )
            )
            sender[0].start()
            sender[0].join(timeout=0.5)
        return response

    store = GitHubStore(
        httpx.Client(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(send_meanwhile),
        ),
        github.repository,
        github.store_app_slug,
        sleep=lambda seconds: None,
    )
    store.send_question(ADA_OF_WILLOW, "C1", "read-the-chain", "Before?")

    store.read_again([ADA_OF_WILLOW])
    sender[0].join()

    texts = [q.payload.text for q in store.record(ADA_OF_WILLOW).all(QuestionPayload)]
    assert texts == ["Before?", "Meanwhile?"]
