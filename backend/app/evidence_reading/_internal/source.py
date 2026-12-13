from __future__ import annotations

import re
from pathlib import Path
from typing import Protocol

from pydantic import TypeAdapter

from .record import EvidenceRecord, NoRecord, NothingToRead, Reading

_LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?")
_STORED = TypeAdapter(EvidenceRecord | NothingToRead)


class EvidenceReading(Protocol):
    def record(self, login: str) -> Reading: ...


class RecordFiles:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def record(self, login: str) -> Reading:
        file = self.folder / f"{login}.json"
        if not _LOGIN.fullmatch(login) or not file.is_file():
            return NoRecord(login=login)
        found = _STORED.validate_json(file.read_bytes())
        if found.login != login:
            raise ValueError(f"{file} holds the record of {found.login}, not {login}")
        return found


class NoEvidenceReading:
    def record(self, login: str) -> Reading:
        return NoRecord(login=login)
