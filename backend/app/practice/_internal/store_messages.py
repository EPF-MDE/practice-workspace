from app.store import SendTooLarge, StoreUnavailable

STORE_UNAVAILABLE = (
    "GitHub, where the workspace stores your work, did not answer. "
    "Nothing was lost: what you typed is still in this browser. Wait a minute and try "
    "again."
)
SEND_TOO_LARGE = (
    "This send is too long to store: shorten your text (or remove unusual characters "
    "pasted into it), "
    "then send again. What you typed is still in this browser."
)


def store_message(error: Exception) -> str | None:
    if isinstance(error, StoreUnavailable):
        return STORE_UNAVAILABLE
    if isinstance(error, SendTooLarge):
        return SEND_TOO_LARGE
    return None
