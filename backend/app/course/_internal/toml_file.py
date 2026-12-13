from __future__ import annotations

import tomllib
from pathlib import Path

from pydantic import BaseModel, ValidationError
from pydantic_core import ErrorDetails


def read_toml[M: BaseModel](
    path: Path, model: type[M], unknown: str
) -> tuple[M | None, list[str]]:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        return None, [f"{path.name}: not valid TOML ({error})"]
    try:
        return model.model_validate(raw), []
    except ValidationError as error:
        return None, [_problem(path.name, e, unknown) for e in error.errors()]


def _problem(file: str, error: ErrorDetails, unknown: str) -> str:
    where = ".".join(str(part) for part in error["loc"]) or "(root)"
    kind = error["type"]
    if kind == "missing":
        return f"{file}: '{where}' is missing"
    if kind == "extra_forbidden":
        return f"{file}: '{where}' is no {unknown}"
    if kind == "string_too_short":
        return f"{file}: '{where}' is empty"
    message = error["ctx"]["error"] if kind == "value_error" else error["msg"]
    return f"{file}: '{where}': {message}"
