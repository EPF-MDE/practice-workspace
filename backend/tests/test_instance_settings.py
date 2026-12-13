from collections.abc import Callable

import pytest

from app.main import create_app
from app.settings import ConfigurationError, Settings

Start = Callable[..., None]


@pytest.fixture
def start(test_settings: Settings) -> Start:
    def started(**instance_settings: str) -> None:
        create_app(settings=test_settings.model_copy(update=instance_settings))

    return started


def test_the_github_store_without_a_repository_refuses_to_start(start: Start) -> None:
    with pytest.raises(ConfigurationError, match=r"WORKSPACE_REPOSITORY\b"):
        start(store="github", store_app_slug="demo-store")


def test_the_github_store_without_the_store_apps_slug_refuses_to_start(
    start: Start,
) -> None:
    with pytest.raises(ConfigurationError, match="WORKSPACE_STORE_APP_SLUG"):
        start(store="github", repository="demo-school/demo-course")


def test_github_repository_reading_without_a_repository_refuses_to_start(
    start: Start,
) -> None:
    with pytest.raises(ConfigurationError, match=r"WORKSPACE_REPOSITORY\b"):
        start(repository_reading="github")


def test_the_github_store_names_every_instance_setting_it_misses(start: Start) -> None:
    with pytest.raises(
        ConfigurationError,
        match=r"WORKSPACE_REPOSITORY and WORKSPACE_STORE_APP_SLUG$",
    ):
        start(store="github")


def test_the_roster_without_a_roster_file_or_a_repository_refuses_to_start(
    start: Start,
) -> None:
    with pytest.raises(ConfigurationError, match=r"WORKSPACE_REPOSITORY\b"):
        start(roster_file="")


AI_PROVIDER = {
    "ai_provider_url": "https://ai-provider.invalid/v1",
    "ai_provider_model": "fictional-model",
    "ai_provider_key": "fictional-key",
}


@pytest.mark.parametrize("missing", sorted(AI_PROVIDER))
def test_the_ai_provider_with_a_setting_missing_refuses_to_start_naming_it(
    start: Start, missing: str
) -> None:
    named = {name: value for name, value in AI_PROVIDER.items() if name != missing}

    with pytest.raises(ConfigurationError, match=rf"WORKSPACE_{missing.upper()}$"):
        start(**named)


def test_the_ai_provider_with_its_address_model_and_key_starts(start: Start) -> None:
    start(sign_in="github", repository_reading="fake", **AI_PROVIDER)
