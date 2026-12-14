from __future__ import annotations

import pytest
from fake_github import FakeGitHub

from app.store import (
    EvidenceRecordPayload,
    Kind,
    NoReadingToFreeze,
    ProvisionalBand,
    ReadingToFreeze,
    Standing,
    Store,
    ValidatedRecordStands,
)

from .conftest import (
    ADA_OF_WILLOW,
    GRACE_OF_CEDAR,
    LENDLY,
    READING,
    TO_FREEZE,
    evidence_record,
    github_store,
)


def _band(record: EvidenceRecordPayload) -> ProvisionalBand:
    return record.competencies[0].provisional_band


def _solid(standing: Standing) -> EvidenceRecordPayload:
    record = evidence_record(standing)
    competency = record.competencies[0].model_copy(
        update={"provisional_band": ProvisionalBand.SOLID}
    )
    return record.model_copy(update={"competencies": [competency]})


def test_a_record_is_none_before_one_is_sent(store: Store) -> None:
    assert store.record(ADA_OF_WILLOW).evidence_record() is None


def test_a_first_record_freezes_the_readings_it_rests_on(store: Store) -> None:
    sent = store.send_evidence_record(ADA_OF_WILLOW, evidence_record(), TO_FREEZE)

    readings = sent.payload.readings
    assert [r.repository for r in readings] == [t.repository for t in TO_FREEZE]
    assert [store.frozen_reading(r) for r in readings] == [t.data for t in TO_FREEZE]
    assert store.record(ADA_OF_WILLOW).evidence_record() == sent


def test_a_newer_record_supersedes_the_older_whole_and_each_reads_by_version(
    store: Store,
) -> None:
    store.send_evidence_record(ADA_OF_WILLOW, evidence_record(), TO_FREEZE)
    store.send_evidence_record(ADA_OF_WILLOW, _solid(Standing.VALIDATED), [])

    record = store.record(ADA_OF_WILLOW)

    latest, first = record.evidence_record(), record.evidence_record(1)
    assert latest is not None
    assert first is not None
    assert (latest.version, latest.payload.standing, _band(latest.payload)) == (
        2,
        Standing.VALIDATED,
        ProvisionalBand.SOLID,
    )
    assert record.evidence_record(2) == latest
    assert (first.version, first.payload.standing, _band(first.payload)) == (
        1,
        Standing.PROPOSED,
        ProvisionalBand.SOLID_TO_BE_JUSTIFIED,
    )
    assert record.evidence_record(3) is None


def test_a_later_record_points_to_the_first_ones_frozen_readings(
    store: Store,
) -> None:
    first = store.send_evidence_record(ADA_OF_WILLOW, evidence_record(), TO_FREEZE)

    later = store.send_evidence_record(
        ADA_OF_WILLOW,
        evidence_record(Standing.VALIDATED),
        [ReadingToFreeze(LENDLY, b'{"read": "again"}')],
    )
    again = store.send_evidence_record(ADA_OF_WILLOW, _solid(Standing.VALIDATED), [])

    assert later.payload.readings == first.payload.readings
    assert again.payload.readings == first.payload.readings
    assert store.frozen_reading(later.payload.readings[0]) == READING


@pytest.mark.parametrize(
    ("earlier", "later"),
    [
        (Standing.PROPOSED, Standing.PROPOSED),
        (Standing.PROPOSED, Standing.VALIDATED),
        (Standing.VALIDATED, Standing.VALIDATED),
    ],
)
def test_a_record_supersedes_one_proposed_or_validated_by_one_validated(
    store: Store, earlier: Standing, later: Standing
) -> None:
    store.send_evidence_record(ADA_OF_WILLOW, evidence_record(earlier), TO_FREEZE)

    written = store.send_evidence_record(ADA_OF_WILLOW, _solid(later), [])

    assert written.version == 2


def test_a_proposed_record_never_supersedes_a_validated_one(store: Store) -> None:
    store.send_evidence_record(
        ADA_OF_WILLOW, evidence_record(Standing.VALIDATED), TO_FREEZE
    )

    with pytest.raises(ValidatedRecordStands, match="ada-willow"):
        store.send_evidence_record(ADA_OF_WILLOW, _solid(Standing.PROPOSED), [])

    latest = store.record(ADA_OF_WILLOW).evidence_record()
    assert latest is not None
    assert (latest.version, latest.payload.standing) == (1, Standing.VALIDATED)


def test_a_first_record_with_no_reading_to_freeze_is_refused(store: Store) -> None:
    with pytest.raises(NoReadingToFreeze, match="ada-willow"):
        store.send_evidence_record(ADA_OF_WILLOW, evidence_record(), [])

    assert store.record(ADA_OF_WILLOW).entries == ()


@pytest.mark.parametrize(
    "change",
    [
        {"reason": " \n"},
        {"verification": "seen"},
        {"level": None},
    ],
    ids=["empty-reason", "no-such-verification", "no-level"],
)
def test_a_point_that_does_not_hold_is_refused(change: dict[str, object]) -> None:
    stored = evidence_record().stored()
    stored["competencies"][0]["points"][0].update(change)

    with pytest.raises(ValueError):
        EvidenceRecordPayload.model_validate(stored)


@pytest.mark.parametrize("band", ["Solid, justified", "Excellent", None])
def test_a_band_the_rule_does_not_give_is_refused(band: str | None) -> None:
    stored = evidence_record().stored()
    stored["competencies"][0]["provisional_band"] = band

    with pytest.raises(ValueError):
        EvidenceRecordPayload.model_validate(stored)


def test_a_record_is_the_same_after_a_restart(github: FakeGitHub) -> None:
    before = github_store(github)
    before.send_evidence_record(ADA_OF_WILLOW, evidence_record(), TO_FREEZE)
    before.send_evidence_record(ADA_OF_WILLOW, _solid(Standing.VALIDATED), [])

    after = github_store(github)

    record = after.record(ADA_OF_WILLOW)
    assert record == before.record(ADA_OF_WILLOW)
    assert [e.kind for e in record.entries] == [Kind.EVIDENCE_RECORD] * 2
    latest = record.evidence_record()
    assert latest is not None
    assert after.frozen_reading(latest.payload.readings[0]) == READING


def test_a_record_another_process_wrote_is_seen_once_read_again(
    github: FakeGitHub,
) -> None:
    instance = github_store(github)
    assert instance.record(ADA_OF_WILLOW).evidence_record() is None
    command = github_store(github)
    command.send_evidence_record(ADA_OF_WILLOW, evidence_record(), TO_FREEZE)
    command.send_evidence_record(
        GRACE_OF_CEDAR, _solid(Standing.VALIDATED), TO_FREEZE[:1]
    )
    assert instance.record(ADA_OF_WILLOW).evidence_record() is None

    ada, grace = instance.read_again([ADA_OF_WILLOW, GRACE_OF_CEDAR])

    ada_record, grace_record = ada.evidence_record(), grace.evidence_record()
    assert ada_record is not None
    assert grace_record is not None
    assert ada_record.payload.standing == Standing.PROPOSED
    assert grace_record.payload.standing == Standing.VALIDATED
    assert instance.frozen_reading(grace_record.payload.readings[0]) == READING


def test_a_frozen_reading_reads_at_its_commit_whatever_its_path_holds_later(
    github: FakeGitHub,
) -> None:
    store = github_store(github)
    sent = store.send_evidence_record(ADA_OF_WILLOW, evidence_record(), TO_FREEZE)
    frozen = sent.payload.readings[0]
    github.commit_by_hand("workspace-data", frozen.path, b'{"written": "over"}')

    assert github_store(github).frozen_reading(frozen) == READING


def test_a_frozen_reading_no_longer_there_reads_as_none(store: Store) -> None:
    sent = store.send_evidence_record(ADA_OF_WILLOW, evidence_record(), TO_FREEZE)
    lost = sent.payload.readings[0].model_copy(
        update={"path": "frozen-readings/ada-willow/lost.json"}
    )

    assert store.frozen_reading(lost) is None
