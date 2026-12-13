from __future__ import annotations

import re
from urllib.parse import urlsplit

__all__ = ["LinkRefused", "https_link"]


class LinkRefused(ValueError):
    pass


def https_link(given: str) -> str:
    link = given.strip()
    if not link.lower().startswith("https://"):
        raise LinkRefused("Give an address that starts with https://")
    if re.search(r"\s", link):
        raise LinkRefused("Give one address, with no space in it")
    try:
        address = urlsplit(link)
        host = address.hostname
    except ValueError:
        host = None
    if not host:
        raise LinkRefused(
            "This address names no site: give the whole address, "
            "such as https://example.com/my-work"
        )
    if "@" in address.netloc:
        raise LinkRefused(
            "This address carries a user name or a password: "
            "remove what stands before the @"
        )
    return link
