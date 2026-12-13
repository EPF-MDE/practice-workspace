from __future__ import annotations

import json
from typing import Any

import pytest
from fake_github import FakeGitHub

from app.store import EvidenceRecordPayload, NoReadingToFreeze, Store

from .conftest import ADA_OF_WILLOW, READING, TO_FREEZE, evidence_record, github_store
from .test_copied_readings import copied


def on(*paths: str, **change: Any) -> EvidenceRecordPayload:
    stored = evidence_record().stored()
    return EvidenceRecordPayload.model_validate(
        stored | {"copied_readings": list(paths)} | change
    )


def nothing_to_read() -> EvidenceRecordPayload:
    return EvidenceRecordPayload.model_validate(
        {"standing": "proposed", "nothing_to_read": True}
    )


def last_written(github: FakeGitHub) -> dict[str, Any]:
    body = github.comments[401][-1]["body"]
    block = json.loads(body.split("```json practice\n", 1)[1].split("\n```", 1)[0])
    payload: dict[str, Any] = block["payload"]
    return payload


def test_a_record_rests_on_copied_readings_alone(store: Store) -> None:
    path = store.send_copied_reading(ADA_OF_WILLOW, copied()).path

    sent = store.send_evidence_record(ADA_OF_WILLOW, on(path), [])

    assert (sent.payload.readings, sent.payload.copied_readings) == ([], [path])
    assert store.record(ADA_OF_WILLOW).evidence_record() == sent


def test_a_record_rests_on_both_kinds_of_readings(store: Store) -> None:
    path = store.send_copied_reading(ADA_OF_WILLOW, copied()).path

    sent = store.send_evidence_record(ADA_OF_WILLOW, on(path), TO_FREEZE)

    assert store.frozen_reading(sent.payload.readings[0]) == READING
    assert len(sent.payload.readings) == len(TO_FREEZE)
    assert sent.payload.copied_readings == [path]
    assert store.record(ADA_OF_WILLOW).evidence_record() == sent


def test_a_record_keeps_the_copied_reading_it_rests_on_once_a_later_one_is_posted(
    store: Store,
) -> None:
    first = store.send_copied_reading(ADA_OF_WILLOW, copied())
    store.send_evidence_record(ADA_OF_WILLOW, on(first.path), [])
    later = store.send_copied_reading(ADA_OF_WILLOW, copied(facts=[]))

    record = store.record(ADA_OF_WILLOW).evidence_record()

    assert record is not None
    assert later.path not in record.payload.copied_readings
    assert [store.copied_reading(p) for p in record.payload.copied_readings] == [first]


def test_the_copied_readings_are_written_as_their_paths(github: FakeGitHub) -> None:
    store = github_store(github)
    path = store.send_copied_reading(ADA_OF_WILLOW, copied()).path

    store.send_evidence_record(ADA_OF_WILLOW, on(path), [])

    assert last_written(github) == evidence_record().stored() | {
        "copied_readings": [path]
    }


def test_a_record_that_says_there_was_nothing_to_read_rests_on_nothing(
    store: Store,
) -> None:
    sent = store.send_evidence_record(ADA_OF_WILLOW, nothing_to_read(), [])

    assert sent.payload.nothing_to_read
    assert (sent.payload.readings, sent.payload.copied_readings) == ([], [])
    assert store.record(ADA_OF_WILLOW).evidence_record() == sent


def test_nothing_to_read_is_written_as_one_field(github: FakeGitHub) -> None:
    github_store(github).send_evidence_record(ADA_OF_WILLOW, nothing_to_read(), [])

    assert last_written(github) == {"standing": "proposed", "nothing_to_read": True}


@pytest.mark.parametrize(
    "change",
    [{}, {"competencies": [], "copied_readings": ["copied-readings/a/b.json"]}],
    ids=["with-levels", "with-a-copied-reading"],
)
def test_a_record_of_something_cannot_say_there_was_nothing_to_read(
    change: dict[str, Any],
) -> None:
    with pytest.raises(ValueError, match="nothing to read"):
        on(**change, nothing_to_read=True)


def test_the_first_record_with_levels_after_nothing_to_read_freezes_its_readings(
    store: Store,
) -> None:
    store.send_evidence_record(ADA_OF_WILLOW, nothing_to_read(), [])

    with pytest.raises(NoReadingToFreeze):
        store.send_evidence_record(ADA_OF_WILLOW, evidence_record(), [])
    sent = store.send_evidence_record(ADA_OF_WILLOW, evidence_record(), TO_FREEZE)

    assert not sent.payload.nothing_to_read
    assert store.frozen_reading(sent.payload.readings[0]) == READING
