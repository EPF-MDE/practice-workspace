from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from .model import (
    FOLLOW_UP,
    INSTRUCTOR,
    MODEL_ANSWER,
    NEAR_MISSES,
    POINT,
    VARIANT,
)
from .parse import COMPETENCY_FILES, front_matter_and_body, whole_tree
from .tree import _Directive, _Node, _walk


@dataclass(frozen=True)
class _WrittenAnchor:
    file: str
    point: str
    parts: tuple[_Directive, ...]


def banding_anchors(directory: str | Path) -> dict[str, str]:
    return {
        anchor.point: written
        for anchor in _anchors(directory)
        if (written := "\n".join(_text(d.children) for d in anchor.parts).strip())
    }


def banding_anchor_report(
    directory: str | Path, scale: Sequence[str], groups: Collection[str]
) -> list[str]:
    levels = scale[1:]
    report: list[str] = []
    for anchor in _anchors(directory):
        where = f"{anchor.file}: point {anchor.point}"
        if not anchor.parts:
            report.append(f"{where} has no Banding Anchor")
            continue
        parts = list(_walk(anchor.parts))
        answered = {d.attrs.get("level") for d in parts if d.name == MODEL_ANSWER}
        report += [
            f"{where}: its Banding Anchor lacks the model answer for level={level}"
            for level in levels
            if level not in answered
        ]
        report += [
            f"{where}: its Banding Anchor has a model answer for level={level or '?'}, "
            "which is no level of the Scale above the lowest"
            for level in sorted(answered - set(levels), key=str)
        ]
        report += [
            f"{where}: its Banding Anchor lacks the {name}"
            for name in (NEAR_MISSES, FOLLOW_UP)
            if not any(d.name == name for d in parts)
        ]
        report += [
            f"{where}: its Banding Anchor has a variant for group={group or '?'}, "
            "which is no Group of the Course"
            for d in parts
            if d.name == VARIANT and (group := d.attrs.get("group")) not in groups
        ]
    return report


def _anchors(directory: str | Path) -> Iterator[_WrittenAnchor]:
    for path in sorted(Path(directory).glob(COMPETENCY_FILES)):
        _, body = front_matter_and_body(path.read_text(encoding="utf-8"))
        nodes = whole_tree(body.split("\n"), path.name, frozenset(), [])
        parts: dict[str, list[_Directive]] = {}
        for point in (d for d in _walk(nodes) if d.name == POINT):
            if "id" in point.attrs:
                parts.setdefault(point.attrs["id"], []).extend(
                    d
                    for d in point.children
                    if isinstance(d, _Directive) and d.name == INSTRUCTOR
                )
        for id, written in parts.items():
            yield _WrittenAnchor(path.name, id, tuple(written))


def _text(nodes: Iterable[_Node]) -> str:
    return "\n".join(
        node if isinstance(node, str) else _text(node.children) for node in nodes
    )
