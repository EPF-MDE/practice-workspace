from __future__ import annotations

from collections.abc import Sequence

from app.settings import Settings

from .fake import FakeProposer
from .proposer import ClaudeCode, Proposer


def proposer_for(
    settings: Settings, levels: Sequence[str]
) -> Proposer | ClaudeCode | None:
    if settings.proposer == "off":
        return None
    if settings.proposer == "auto" and settings.proposals_key:
        return ClaudeCode(settings.proposals_key)
    if settings.proposer == "fake" or settings.sign_in == "fake":
        return FakeProposer(levels)
    return None
