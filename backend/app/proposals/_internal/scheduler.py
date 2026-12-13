from __future__ import annotations

import logging
import threading
from collections import deque
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import Executor, Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.closing import Scale
from app.link_content import LinkReader
from app.roster import Student
from app.settings import Settings
from app.store import Entry, EvalAnswerPayload, ProposalPayload, Store, StoreUnavailable

from .pace import ProposalPace
from .proposer import AnswerKey, Proposed, Proposer
from .reading import (
    Thresholds,
    Waiting,
    key_of,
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


class Proposals:
    def __init__(
        self,
        store: Store,
        students: Callable[[], Iterable[Student]],
        proposer: Proposer | None,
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
        self._clock = clock
        self._interval = timedelta(seconds=settings.proposer_minimum_interval_seconds)
        self._token_budget = settings.proposer_token_budget_per_call
        self._thresholds = Thresholds(
            settings.proposal_borderline_below,
            settings.proposal_long_defocus_seconds,
        )
        self._pace = ProposalPace(store.writes_since)
        self._waiting: list[Waiting] = []
        self._ready: deque[_Ready] = deque()
        self._held: set[AnswerKey] = set()
        self._to_read: list[Callable[[], Iterable[Student]]] = [students]
        self._last_call: datetime | None = None
        self._lock = threading.Lock()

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
        self._call_if_due(now)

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
            new = [w for w in found if w.item.key not in self._held]
            self._held.update(w.item.key for w in new)
        to_read = [w for w in new if self._links and reads_its_link(w.item)]
        self._join_the_queue([w for w in new if w not in to_read])
        given_up_at = self._clock() + READ_DEADLINE
        for waiting in to_read:
            future = self._link_reads().submit(self._read_the_link, waiting)
            with self._lock:
                self._being_read.append(_BeingRead(future, waiting, given_up_at))

    def _join_the_queue(self, waiting: Iterable[Waiting]) -> None:
        with self._lock:
            self._waiting = sorted(
                [*self._waiting, *waiting],
                key=lambda w: (w.sent_at, w.item.key.github_id),
            )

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
            self._held.discard(key_of(ready.student, ready.proposal))

    def _call_if_due(self, now: datetime) -> None:
        if self._proposer is None:
            return
        if self._last_call is not None and now - self._last_call < self._interval:
            return
        batch = self._take_a_batch()
        if not batch:
            return
        self._last_call = now
        try:
            proposed = self._proposer.propose([w.item for w in batch])
        except Exception as error:
            logger.warning("The Proposer failed on %d answers: %s", len(batch), error)
            self._back_to_the_head(batch)
            return
        self._keep(batch, proposed)

    def _take_a_batch(self) -> list[Waiting]:
        with self._lock:
            batch: list[Waiting] = []
            tokens = 0
            for waiting in self._waiting:
                tokens += waiting.item.tokens
                if batch and tokens > self._token_budget:
                    break
                batch.append(waiting)
            self._waiting = self._waiting[len(batch) :]
            return batch

    def _keep(self, batch: list[Waiting], proposed: Proposed) -> None:
        by_key = {answer.key: answer for answer in proposed.answers}
        missing: list[Waiting] = []
        ready: list[_Ready] = []
        for waiting in batch:
            answer = by_key.get(waiting.item.key)
            summary = proposed.summaries.get(waiting.item.key.github_id)
            payload = (
                None
                if answer is None or not summary
                else proposal(waiting, answer, summary, self._scale, self._thresholds)
            )
            if payload is None:
                missing.append(waiting)
            else:
                ready.append(_Ready(waiting.student, waiting.competency, payload))
        with self._lock:
            self._ready.extend(ready)
        if missing:
            logger.warning("%d answers back to the head of the queue", len(missing))
            self._back_to_the_head(missing)

    def _back_to_the_head(self, batch: list[Waiting]) -> None:
        with self._lock:
            self._waiting = [*batch, *self._waiting]
