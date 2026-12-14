from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping

from .model import BANDS
from .readings import reading_problems
from .tree import _Directive

BASIC, SOLID, OUTSTANDING = BANDS
PROOF = "proof"


def is_a_point_id(competency: str, id: str) -> bool:
    return re.fullmatch(rf"{competency}\.[a-z]", id) is not None


def point_problems(competency: str, d: _Directive, where: str) -> list[str]:
    if not is_a_point_id(competency, d.attrs.get("id", "")):
        return [f"{where}: a point needs {{#{competency}.<letter> band=...}}"]
    point = f"{where}: point {d.attrs['id']} of {competency}"
    problems = []
    if d.attrs.get("band") not in BANDS:
        problems.append(f"{point}: its band is one of {BANDS}")
    proofs = [c for c in d.children if isinstance(c, _Directive) and c.name == PROOF]
    if len(proofs) > 1:
        problems.append(f"{point}: has one proof sentence, not more")
    if not proofs:
        problems.append(f"{point}: has no proof: add a '::: {PROOF}' block")
    return problems + reading_problems(point, d.attrs)


def band_problems(source: str, competency: str, bands: Mapping[str, str]) -> list[str]:
    if not bands:
        return []
    counted = Counter(bands.values())
    if counted[BASIC] == 1 and counted[SOLID] >= 1 and counted[OUTSTANDING] == 1:
        return []
    return [
        f"{source}: {competency} has exactly one {BASIC} point, at least one "
        f"{SOLID} point and exactly one {OUTSTANDING} point, not "
        + ", ".join(f"{counted[band]} {band}" for band in BANDS)
    ]
