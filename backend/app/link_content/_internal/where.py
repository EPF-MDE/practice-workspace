from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import unquote, urlsplit


class Host(StrEnum):
    GITHUB = "github.com"
    GITLAB = "gitlab.com"


class Kind(StrEnum):
    FILE = "file"
    PULL_REQUEST = "pull-request"
    DIRECTORY = "directory"


@dataclass(frozen=True)
class Where:
    host: Host
    project: str
    kind: Kind
    ref: str | None = None
    path: str = ""
    number: int | None = None


_SEGMENT = re.compile(r"^[\w.-]+$")
_HOSTS = {
    "github.com": Host.GITHUB,
    "www.github.com": Host.GITHUB,
    "gitlab.com": Host.GITLAB,
    "www.gitlab.com": Host.GITLAB,
}


def where(link: str) -> Where | None:
    try:
        address = urlsplit(link.strip())
        port = address.port
    except ValueError:
        return None
    host = _HOSTS.get((address.hostname or "").lower())
    if (
        address.scheme.lower() != "https"
        or host is None
        or port is not None
        or "@" in address.netloc
    ):
        return None
    parts = [unquote(p) for p in address.path.split("/") if p]
    if not all(_SEGMENT.match(p) and p not in (".", "..") for p in parts):
        return None
    if host == Host.GITHUB:
        return _on_github(parts[:2], parts[2:])
    if "-" in parts:
        at = parts.index("-")
        return _on_gitlab(parts[:at], parts[at + 1 :])
    return _on_gitlab(parts, [])


def _on_github(project: list[str], rest: list[str]) -> Where | None:
    if len(project) < 2:
        return None
    name = f"{project[0]}/{project[1].removesuffix('.git')}"
    return _of(Host.GITHUB, name, rest, "pull")


def _on_gitlab(project: list[str], rest: list[str]) -> Where | None:
    if len(project) < 2:
        return None
    return _of(Host.GITLAB, "/".join(project), rest, "merge_requests")


def _of(host: Host, project: str, rest: list[str], pulls: str) -> Where | None:
    if not rest:
        return Where(host, project, Kind.DIRECTORY)
    match rest:
        case ["blob", ref, *path] if path:
            return Where(host, project, Kind.FILE, ref, "/".join(path))
        case ["tree", ref, *path]:
            return Where(host, project, Kind.DIRECTORY, ref, "/".join(path))
        case [found, number, *_] if found == pulls and number.isdigit():
            return Where(host, project, Kind.PULL_REQUEST, number=int(number))
    return None
