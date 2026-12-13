from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from .parse import _COMMENT, _FRONT_MATTER, _whole_tree
from .tree import _Node, _walk

POINT, INSTRUCTOR = "point", "instructor"


def banding_anchors(directory: str | Path) -> dict[str, str]:
    anchors: dict[str, str] = {}
    for path in sorted(Path(directory).glob("c[0-9].md")):
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        front = _FRONT_MATTER.match(text)
        body = _COMMENT.sub("", text[front.end() :] if front else text)
        nodes = _whole_tree(body.split("\n"), path.name, frozenset(), [])
        for point in (d for d in _walk(nodes) if d.name == POINT):
            written = "\n".join(
                _text(d.children)
                for d in point.children
                if not isinstance(d, str) and d.name == INSTRUCTOR
            ).strip()
            if written and "id" in point.attrs:
                anchors[point.attrs["id"]] = written
    return anchors


def _text(nodes: Iterable[_Node]) -> str:
    return "\n".join(
        node if isinstance(node, str) else _text(node.children) for node in nodes
    )
