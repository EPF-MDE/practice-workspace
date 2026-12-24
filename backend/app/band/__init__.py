from __future__ import annotations

from collections.abc import Mapping

from app.content import BANDS
from app.store import ProvisionalBand

BASIC, SOLID, OUTSTANDING = BANDS


def band_by_the_rule(
    ranks: Mapping[str, int], bands: Mapping[str, str], top: int
) -> ProvisionalBand | None:
    basic = [p for p, b in bands.items() if b == BASIC]
    solid = [p for p, b in bands.items() if b == SOLID]
    outstanding = [p for p, b in bands.items() if b == OUTSTANDING]
    if len(basic) != 1 or not solid or len(outstanding) != 1:
        return None
    but_one = max(top - 1, 0)
    solid_holds = all(ranks[p] >= but_one for p in solid) and any(
        ranks[p] == top for p in solid
    )
    basic_above = ranks[basic[0]] > 0
    if solid_holds and not basic_above:
        return ProvisionalBand.SOLID_TO_BE_JUSTIFIED
    if solid_holds:
        return (
            ProvisionalBand.OUTSTANDING
            if ranks[outstanding[0]] >= but_one
            else ProvisionalBand.SOLID
        )
    if basic_above:
        return ProvisionalBand.BASIC
    if any(rank > 0 for rank in ranks.values()):
        return ProvisionalBand.NEEDS_WORK
    return ProvisionalBand.RESIT_NOT_EVALUABLE


def at_the_edge(
    ranks: Mapping[str, int], bands: Mapping[str, str], top: int
) -> set[str]:
    now = band_by_the_rule(ranks, bands, top)
    if now is None:
        return set()
    return {
        point
        for point, rank in ranks.items()
        for moved in (rank - 1, rank + 1)
        if 0 <= moved <= top
        and band_by_the_rule({**ranks, point: moved}, bands, top) != now
    }


def lowest_rank_for_its_band(
    point: str, bands: Mapping[str, str], top: int
) -> int | None:
    every_point_at_the_top = dict.fromkeys(bands, top)
    highest = band_by_the_rule(every_point_at_the_top, bands, top)
    if highest is None or point not in bands:
        return None
    return next(
        rank
        for rank in range(top + 1)
        if band_by_the_rule({**every_point_at_the_top, point: rank}, bands, top)
        == highest
    )
