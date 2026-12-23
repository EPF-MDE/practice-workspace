from __future__ import annotations

import logging
import threading
from collections import deque
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import Executor, Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from app.closing import Scale
from app.link_content import LinkReader
from app.roster import Student
from app.settings import Settings
from app.store import (
    Entry,
    EvalAnswerPayload,
    ProposalPayload,
    Record,
    Store,
    StoreUnavailable,
)

from .batch_format import (
    INSTRUCTIONS,
    LabelledBatch,
    ResponseUnreadable,
    labelled,
    read_reply,
)
from .loans import Loan, Queue
from .pace import ProposalPace
from .proposer import AnswerKey, ClaudeCode, Proposed, Proposer
from .reading import (
    Thresholds,
    Waiting,
    proposal,
    reads_its_link,
    to_wait,
    unproposed,
    with_link_content,
)

logger = logging.getLogger(__name__)
TICK_SECONDS = 1.0
LINKS_READ_AT_ONCE = 4
READ_DEADLINE = timedelta(seconds=30)
NOTHING_PROPOSED = Proposed((), {})


@dataclass(frozen=True)
class _BeingRead:
    future: Future[Waiting]
    waiting: Waiting
    given_up_at: datetime


@dataclass(frozen=True)
class _Ready:
    student: Student
    competency: str
    proposal: ProposalPayload


@dataclass(frozen=True)
class Batch:
    id: str
    instructions: str
    document: dict[str, Any]


@dataclass(frozen=True)
class ProposalsStatus:
    last_batch_asked_seconds_ago: int | None
    answers_waiting: int


class BatchUnknown(LookupError):
    pass


class Proposals:
    def __init__(
        self,
        store: Store,
        students: Callable[[], Iterable[Student]],
        proposer: Proposer | ClaudeCode | None,
        scale: Scale,
        settings: Settings,
        clock: Callable[[], datetime],
        links: LinkReader | None = None,
        reading_day_at: datetime | None = None,
        reads: Executor | None = None,
    ):
        self._store = store
        self._links = links
        self._reading_day_at = reading_day_at
        self._reads = reads
        self._being_read: list[_BeingRead] = []
        self._proposer = proposer
        self._scale = scale
        self._levels = [level.id for level in scale.levels]
        self._clock = clock
        self._thresholds = Thresholds(
            settings.proposal_borderline_below,
            settings.proposal_long_defocus_seconds,
        )
        self._pace = ProposalPace(store.writes_since)
        self._queue = Queue(settings.proposer_token_budget_per_call)
        self._ready: deque[_Ready] = deque()
        self._taken_in: set[AnswerKey] = set()
        self._to_read: list[Callable[[], Iterable[Student]]] = [students]
        self._last_asked_at: datetime | None = None
        self._lock = threading.Lock()

    @property
    def key(self) -> str | None:
        return self._proposer.key if isinstance(self._proposer, ClaudeCode) else None

    def lend(self) -> Batch | None:
        now = self._clock()
        with self._lock:
            self._last_asked_at = now
            loan = self._queue.lend(now)
        if loan is None:
            return None
        return Batch(loan.id, INSTRUCTIONS, self._labelled(loan).document)

    def status(self, records: Iterable[Record], now: datetime) -> ProposalsStatus:
        with self._lock:
            asked_at = self._last_asked_at
        return ProposalsStatus(
            last_batch_asked_seconds_ago=None
            if asked_at is None
            else int((now - asked_at).total_seconds()),
            answers_waiting=sum(1 for record in records for _ in unproposed(record)),
        )

    def take_reply(self, batch_id: str, text: str) -> int:
        with self._lock:
            loan = self._queue.loan(batch_id)
        if loan is None:
            raise BatchUnknown("The Instance knows no such batch: ask for the next.")
        try:
            proposed = read_reply(self._labelled(loan), text)
        except ResponseUnreadable as error:
            logger.warning("A reply could not be read: %s", error)
            proposed = NOTHING_PROPOSED
        return self._keep(loan, proposed)

    def queue(self, student: Student, answer: Entry[EvalAnswerPayload]) -> None:
        if self._proposer is None:
            return
        waiting = to_wait(self._store.record(student), answer)
        if waiting is not None:
            self._hold([waiting])

    def queue_unproposed(self, students: Sequence[Student]) -> None:
        if self._proposer is None:
            return
        with self._lock:
            self._to_read.append(lambda: students)

    def tick(self) -> None:
        now = self._clock()
        self._read_what_was_asked()
        self._take_what_was_read(now)
        self._write_one(now)
        self._propose_here(now)

    def tick_in_background(self) -> Callable[[], None]:
        stop = threading.Event()
        if self._proposer is None:
            return stop.set

        def run() -> None:
            while not stop.wait(TICK_SECONDS):
                try:
                    self.tick()
                except Exception:
                    logger.exception("The Proposals' tick failed")

        thread = threading.Thread(target=run, name="proposals", daemon=True)
        thread.start()
        return stop.set

    def _hold(self, found: Iterable[Waiting]) -> None:
        with self._lock:
            new = [w for w in found if w.item.key not in self._taken_in]
            self._taken_in.update(w.item.key for w in new)
        to_read = [w for w in new if self._links and reads_its_link(w.item)]
        self._join_the_queue([w for w in new if w not in to_read])
        given_up_at = self._clock() + READ_DEADLINE
        for waiting in to_read:
            future = self._link_reads().submit(self._read_the_link, waiting)
            with self._lock:
                self._being_read.append(_BeingRead(future, waiting, given_up_at))

    def _join_the_queue(self, waiting: Iterable[Waiting]) -> None:
        with self._lock:
            self._queue.join(waiting)

    def _link_reads(self) -> Executor:
        with self._lock:
            if self._reads is None:
                self._reads = ThreadPoolExecutor(
                    LINKS_READ_AT_ONCE, thread_name_prefix="link-reading"
                )
            return self._reads

    def _read_the_link(self, waiting: Waiting) -> Waiting:
        if self._links is None or waiting.item.link is None:
            return waiting
        try:
            content = self._links.read(waiting.item.link)
        except Exception:
            logger.exception("A link was not read")
            content = None
        return with_link_content(waiting, content, self._reading_day_at)

    def _take_what_was_read(self, now: datetime) -> None:
        with self._lock:
            reading, self._being_read = self._being_read, []
            done = [r for r in reading if r.future.done()]
            late = [r for r in reading if not r.future.done() and now >= r.given_up_at]
            self._being_read = [r for r in reading if r not in done and r not in late]
        for read in late:
            read.future.cancel()
            logger.warning("A link was not read within %s", READ_DEADLINE)
        self._join_the_queue(
            [*(r.future.result() for r in done), *(r.waiting for r in late)]
        )

    def _read_what_was_asked(self) -> None:
        with self._lock:
            asked, self._to_read = self._to_read, []
        for students in asked:
            try:
                records = self._store.records(list(students()))
            except StoreUnavailable as error:
                logger.warning("Unproposed answers not read yet: %s", error)
                with self._lock:
                    self._to_read.append(students)
                continue
            self._hold(w for record in records for w in unproposed(record))

    def _write_one(self, now: datetime) -> None:
        with self._lock:
            if not self._ready or not self._pace.allows(now):
                return
            ready = self._ready.popleft()
        try:
            self._store.send_proposal(ready.student, ready.competency, ready.proposal)
        except StoreUnavailable as error:
            logger.warning("A proposal waits for the Store: %s", error)
            with self._lock:
                self._ready.appendleft(ready)
            return
        with self._lock:
            self._pace.written(now)

    def _propose_here(self, now: datetime) -> None:
        if self._proposer is None or isinstance(self._proposer, ClaudeCode):
            return
        with self._lock:
            loan = self._queue.lend(now)
        if loan is None:
            return
        try:
            proposed = self._proposer.propose([w.item for w in loan.answers])
        except Exception as error:
            logger.warning(
                "The Proposer failed on %d answers: %s", len(loan.answers), error
            )
            with self._lock:
                self._queue.take_back(loan)
            return
        self._keep(loan, proposed)

    def _keep(self, loan: Loan, proposed: Proposed) -> int:
        valid = self._valid(loan, proposed)
        with self._lock:
            first_proposed = self._queue.end(loan, valid.keys())
            self._ready.extend(
                ready for key, ready in valid.items() if key in first_proposed
            )
        if len(valid) < len(loan.answers):
            logger.warning(
                "%d answers of %d got no valid proposal",
                len(loan.answers) - len(valid),
                len(loan.answers),
            )
        return len(first_proposed)

    def _labelled(self, loan: Loan) -> LabelledBatch:
        return labelled(self._levels, [w.item for w in loan.answers])

    def _valid(self, loan: Loan, proposed: Proposed) -> dict[AnswerKey, _Ready]:
        by_key = {answer.key: answer for answer in proposed.answers}
        valid: dict[AnswerKey, _Ready] = {}
        for waiting in loan.answers:
            key = waiting.item.key
            answer = by_key.get(key)
            summary = proposed.summaries.get(key.github_id)
            if answer is None or not summary:
                continue
            payload = proposal(waiting, answer, summary, self._scale, self._thresholds)
            if payload is not None:
                valid[key] = _Ready(waiting.student, waiting.competency, payload)
        return valid
