from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPOSITORY_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class ConfigurationError(RuntimeError):
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="WORKSPACE_",
        env_file=_REPOSITORY_ROOT_ENV,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    sign_in: Literal["github", "fake"] = "github"
    session_secret: str = ""
    public_url: str = "http://localhost:8000"
    instructor_github_id: int | None = None

    repository: str = ""
    store: Literal["memory", "github"] = "memory"
    store_label: str = "practice"
    data_branch: str = "workspace-data"
    course_folder: str = ""
    roster_file: str = ""
    repository_reading: Literal["auto", "fake", "github"] = "auto"
    repository_readings_dir: str = ""

    github_app_id: str = ""
    github_app_slug: str = ""
    github_app_client_id: str = ""
    github_app_client_secret: str = ""
    github_app_private_key_base64: str = ""
    github_app_installation_id: str = ""

    store_app_id: str = ""
    store_app_slug: str = ""
    store_app_client_id: str = ""
    store_app_client_secret: str = ""
    store_app_private_key_base64: str = ""
    store_app_installation_id: str = ""

    proposer: Literal["auto", "fake", "off"] = "auto"
    proposals_key: str = ""
    proposer_minimum_interval_seconds: float = Field(default=35.0, gt=0)
    proposer_token_budget_per_call: int = Field(default=60_000, gt=0)
    proposal_borderline_below: float = Field(default=0.3, ge=0, le=1)
    proposal_long_defocus_seconds: int = Field(default=120, ge=0)
    debrief_minutes_before_the_end: int = Field(default=45, ge=0)
    ai_provider_url: str = ""
    ai_provider_model: str = ""
    ai_provider_key: str = ""

    tldraw_license_key: str = ""

    posthog_project_token: str = ""
    posthog_host: str = ""
    posthog_environment: str = ""
    error_check_key: str = ""

    @field_validator("instructor_github_id", mode="before")
    @classmethod
    def _unset_when_empty(cls, value: object) -> object:
        return None if value == "" else value

    def require(self, needed_by: str, *names: str) -> None:
        prefix = self.model_config.get("env_prefix", "")
        missing = [
            f"{prefix}{name}".upper() for name in names if not getattr(self, name)
        ]
        if missing:
            settings = "setting" if len(missing) == 1 else "settings"
            raise ConfigurationError(
                f"{needed_by} needs the Instance {settings} {' and '.join(missing)}"
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
