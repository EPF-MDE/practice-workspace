from __future__ import annotations

from collections.abc import Sequence
from http import HTTPStatus

import httpx

from app.settings import Settings

from .chat_format import chat_request, read_completion
from .fake import FakeProposer
from .proposer import ClaudeCode, Proposed, Proposer, ToPropose

CALL_TIMEOUT_SECONDS = 120.0
PROVIDER_SETTINGS = ("ai_provider_url", "ai_provider_model", "ai_provider_key")


class ProviderFailed(RuntimeError):
    pass


class ProviderProposer:
    def __init__(
        self,
        url: str,
        model: str,
        key: str,
        levels: Sequence[str],
        client: httpx.Client | None = None,
    ):
        self._address = f"{url.rstrip('/')}/chat/completions"
        self._model = model
        self._key = key
        self._levels = tuple(levels)
        self._client = client or httpx.Client(timeout=CALL_TIMEOUT_SECONDS)

    @classmethod
    def of(cls, settings: Settings, levels: Sequence[str]) -> ProviderProposer:
        return cls(
            settings.ai_provider_url,
            settings.ai_provider_model,
            settings.ai_provider_key,
            levels,
        )

    def propose(self, batch: Sequence[ToPropose]) -> Proposed:
        request = chat_request(self._model, self._levels, batch)
        try:
            response = self._client.post(
                self._address,
                json=request.body,
                headers={"Authorization": f"Bearer {self._key}"},
            )
        except httpx.HTTPError as error:
            raise ProviderFailed(
                f"The AI provider could not be reached: {type(error).__name__}"
            ) from None
        if response.status_code == HTTPStatus.TOO_MANY_REQUESTS:
            raise ProviderFailed("The AI provider refused the call: too many calls")
        if not response.is_success:
            raise ProviderFailed(f"The AI provider answered {response.status_code}")
        try:
            return read_completion(request, response.json())
        except ValueError as error:
            raise ProviderFailed(
                f"The AI provider's response could not be read: {type(error).__name__}"
            ) from None


def proposer_for(
    settings: Settings, levels: Sequence[str]
) -> Proposer | ClaudeCode | None:
    provider_named = any(getattr(settings, name) for name in PROVIDER_SETTINGS)
    if provider_named:
        settings.require("Proposals by the AI provider", *PROVIDER_SETTINGS)
    if settings.proposer == "off":
        return None
    if settings.proposer == "auto" and settings.proposals_key:
        return ClaudeCode(settings.proposals_key)
    if settings.proposer == "auto" and provider_named:
        return ProviderProposer.of(settings, levels)
    if settings.proposer == "fake" or settings.sign_in == "fake":
        return FakeProposer(levels)
    return None
