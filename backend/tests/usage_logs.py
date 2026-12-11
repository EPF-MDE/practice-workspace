import logging
from typing import Any

import pytest


def logged(
    caplog: pytest.LogCaptureFixture, event: str, level: int = logging.INFO
) -> list[dict[str, Any]]:
    return [
        vars(record)
        for record in caplog.records
        if getattr(record, "event", None) == event and record.levelno == level
    ]
