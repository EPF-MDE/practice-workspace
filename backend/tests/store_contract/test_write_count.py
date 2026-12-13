from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.store import Store

from .conftest import ADA_OF_WILLOW, GRACE_OF_CEDAR


def test_the_store_counts_its_writes_since_an_instant_and_no_read(store: Store) -> None:
    before = datetime.now(UTC) - timedelta(seconds=1)
    store.send_answer(ADA_OF_WILLOW, "C1", "guided-calculation", {"s": "one"})
    sent = store.writes_since(before)
    store.record(ADA_OF_WILLOW)
    store.records([ADA_OF_WILLOW, GRACE_OF_CEDAR])
    store.read_again([ADA_OF_WILLOW])

    store.send_answer(ADA_OF_WILLOW, "C1", "guided-calculation", {"s": "two"})

    assert sent >= 1
    assert store.writes_since(before) == sent + 1
    assert store.writes_since(datetime.now(UTC) + timedelta(seconds=1)) == 0
