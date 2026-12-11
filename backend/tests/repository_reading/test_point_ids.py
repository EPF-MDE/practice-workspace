from app.repository_reading import PointId, RepositoryReading

from .conftest import Recorded

SWAP = {PointId.C2_A: PointId.C2_B, PointId.C2_B: PointId.C2_A}


def test_a_reading_stored_before_c2a_and_c2b_were_swapped_reads_under_the_new_ids(
    recorded: type[Recorded],
) -> None:
    r = recorded("deleted-pr-branch")
    reading = r.reader.read(r.student)
    stored = reading.to_dict()
    del stored["point_ids"]
    c2 = stored["competencies"]["C2"]
    for fact in c2["facts"]:
        fact["point"] = SWAP.get(fact["point"], fact["point"])
    c2["nothing_found"] = [SWAP.get(p, p) for p in c2["nothing_found"]]

    assert RepositoryReading.from_dict(stored) == reading
