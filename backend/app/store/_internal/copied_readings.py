from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC
from enum import StrEnum
from pathlib import PureWindowsPath
from typing import Annotated, Protocol

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from app.roster import Student

from .unavailable import StoreUnavailable

COPIED_READINGS_FOLDER = "copied-readings"
TRIES = 5
_FILE_NAME = re.compile(r"(?P<link>[0-9a-f]{16})-\d{8}T\d{6}Z-(?P<number>\d{4,})\.json")
_PATH = re.compile(rf"{COPIED_READINGS_FOLDER}/[A-Za-z0-9_-]+/{_FILE_NAME.pattern}")


class Tie(StrEnum):
    VOICE = "voice"
    ACCOUNT = "account"
    COMMITS = "commits"


type NotBlank = Annotated[str, Field(pattern=r"\S")]


class _Part(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


def _inside_the_copy(path: str) -> str:
    as_windows = PureWindowsPath(path)
    if not path.strip() or as_windows.anchor or ".." in as_windows.parts:
        raise ValueError(f"{path!r} is not a path inside the Student's copy")
    return path


class CopiedFilePayload(_Part):
    path: Annotated[str, AfterValidator(_inside_the_copy)]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class CopiedFactPayload(_Part):
    point: str
    file: str
    minute: int | None = Field(default=None, ge=0)
    seen: NotBlank
    credited_to: NotBlank
    tied_by: list[Tie] = Field(default_factory=list)


class CopiedReadingPayload(_Part):
    link: NotBlank
    copied_at: AwareDatetime
    competencies: list[str] = Field(min_length=1)
    files: list[CopiedFilePayload]
    facts: list[CopiedFactPayload]

    @model_validator(mode="after")
    def _each_fact_is_in_a_listed_file(self) -> CopiedReadingPayload:
        listed = {file.path for file in self.files}
        if len(listed) != len(self.files):
            raise ValueError("a file is on the list twice")
        missing = sorted({fact.file for fact in self.facts} - listed)
        if missing:
            raise ValueError(f"a fact names {', '.join(missing)}, not on the list")
        return self


class _StoredFile(CopiedReadingPayload):
    github_id: int
    login: str


@dataclass(frozen=True)
class StoredCopiedReading:
    path: str
    github_id: int
    login: str
    reading: CopiedReadingPayload


class CopiedReadingFiles(Protocol):
    def names(self, folder: str) -> list[str]: ...

    def read_if_there(self, path: str) -> bytes | None: ...

    def create(self, path: str, data: bytes, message: str) -> bool: ...


def _folder(student: Student) -> str:
    return f"{COPIED_READINGS_FOLDER}/{student.github_login}"


def _link_id(link: str) -> str:
    return hashlib.sha256(link.encode()).hexdigest()[:16]


def _next_name(names: list[str], reading: CopiedReadingPayload) -> str:
    link = _link_id(reading.link)
    numbers = [
        int(found["number"])
        for found in map(_FILE_NAME.fullmatch, names)
        if found is not None and found["link"] == link
    ]
    copied_at = reading.copied_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{link}-{copied_at}-{max(numbers, default=0) + 1:04}.json"


def _encode(student: Student, reading: CopiedReadingPayload) -> bytes:
    stored = {
        "github_id": student.github_id,
        "login": student.github_login,
        **reading.model_dump(mode="json", exclude_defaults=True),
    }
    return (json.dumps(stored, indent=1, ensure_ascii=False) + "\n").encode()


def _decode(path: str, data: bytes) -> StoredCopiedReading:
    stored = _StoredFile.model_validate_json(data)
    reading = CopiedReadingPayload.model_validate(
        stored.model_dump(exclude={"github_id", "login"})
    )
    return StoredCopiedReading(path, stored.github_id, stored.login, reading)


@dataclass(frozen=True)
class CopiedReadings:
    files: CopiedReadingFiles
    sleep: Callable[[float], None]

    def send(
        self, student: Student, reading: CopiedReadingPayload
    ) -> StoredCopiedReading:
        folder, data = _folder(student), _encode(student, reading)
        message = f"data: a copied reading of {student.github_login}"
        for attempt in range(TRIES):
            path = f"{folder}/{_next_name(self.files.names(folder), reading)}"
            if self.files.create(path, data, message):
                return _decode(path, data)
            self.sleep(0.5 * (attempt + 1))
        raise StoreUnavailable(f"no copied reading written under {folder}")

    def at(self, path: str) -> StoredCopiedReading | None:
        if _PATH.fullmatch(path) is None:
            return None
        data = self.files.read_if_there(path)
        return None if data is None else _decode(path, data)

    def current(self, student: Student) -> list[StoredCopiedReading]:
        folder = _folder(student)
        latest = {
            found["link"]: name
            for name in sorted(self.files.names(folder))
            if (found := _FILE_NAME.fullmatch(name)) is not None
        }
        return [
            stored
            for name in latest.values()
            if (stored := self.at(f"{folder}/{name}")) is not None
        ]
