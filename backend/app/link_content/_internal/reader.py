from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Protocol

import httpx

from app.repository_reading import GitHub, GitHubError

from .content import LinkContent
from .github import read_on_github
from .gitlab import gitlab_client, read_on_gitlab
from .where import Host, where

logger = logging.getLogger(__name__)


class LinkReader(Protocol):
    def read(self, link: str) -> LinkContent | None: ...


class HostedLinkReader:
    def __init__(
        self,
        github: Callable[[], GitHub] | None,
        gitlab: httpx.Client | None = None,
    ):
        self._make_github = github
        self._github: GitHub | None = None
        self._gitlab = gitlab or gitlab_client()
        self._lock = threading.Lock()

    def read(self, link: str) -> LinkContent | None:
        found = where(link)
        if found is None:
            return None
        try:
            if found.host == Host.GITLAB:
                return read_on_gitlab(self._gitlab, found)
            github = self._github_or_none()
            return None if github is None else read_on_github(github, found)
        except (httpx.HTTPError, GitHubError, ValueError) as error:
            logger.warning("A link was not read: %s", type(error).__name__)
            return None

    def _github_or_none(self) -> GitHub | None:
        with self._lock:
            if self._github is None and self._make_github is not None:
                self._github = self._make_github()
            return self._github
