import logging
from typing import Any

import posthog

from app import observability


class FakePostHog(posthog.Posthog):
    def __init__(self) -> None:
        super().__init__("fake-token", host="http://posthog.invalid", sync_mode=True)
        self.exceptions: list[dict[str, Any]] = []

    def capture(self, event: str, **kwargs: Any) -> str:
        assert event == "$exception"
        self.exceptions.append(kwargs)
        return "captured"


def test_a_caught_exception_reaches_error_tracking_with_the_requests_identity() -> None:
    client = FakePostHog()
    signals = observability.connect(client)
    try:
        with signals.request_context("42", path="/api/x"):
            try:
                raise ValueError("unreadable")
            except ValueError:
                logging.getLogger("app.somewhere").exception("Could not read")
    finally:
        signals.shutdown()

    (captured,) = client.exceptions
    assert captured["distinct_id"] == "42"
    (exception,) = captured["properties"]["$exception_list"]
    assert exception["type"] == "ValueError"
    assert captured["properties"]["logger"] == "app.somewhere"


def test_an_exception_the_request_context_sent_is_not_sent_again() -> None:
    client = FakePostHog()
    signals = observability.connect(client)
    try:
        try:
            with signals.request_context("42"):
                raise RuntimeError("uncaught")
        except RuntimeError:
            logging.getLogger("uvicorn.error").exception("Exception in ASGI app")
    finally:
        signals.shutdown()

    assert len(client.exceptions) == 1


def test_an_error_logged_without_an_exception_is_not_sent() -> None:
    client = FakePostHog()
    signals = observability.connect(client)
    try:
        logging.getLogger("app.somewhere").error("No exception here")
    finally:
        signals.shutdown()

    assert client.exceptions == []
