"""Application configuration via Pydantic Settings + .env file."""

from __future__ import annotations

import logging
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration for the Generic Upgrade Agent.

    Values are loaded from environment variables or a ``.env`` file in the
    current working directory.  The ``.env.example`` file documents every
    available option.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── Gemini ─────────────────────────────────────────────────────────────────
    gemini_api_key: str = Field(
        ...,
        description="Google Gemini API key (https://aistudio.google.com/app/apikey)",
    )
    gemini_model: str = Field(
        "gemini-1.5-pro",
        description="Gemini model name: gemini-1.5-pro | gemini-1.5-flash | gemini-2.0-flash-exp",
    )

    # ── Behaviour ──────────────────────────────────────────────────────────────
    max_repo_size_mb: int = Field(
        100,
        gt=0,
        description="Maximum repository size the agent will scan (in MB).",
    )
    dry_run: bool = Field(
        False,
        description="When True the refactor agent will NOT write any changes to disk.",
    )

    # ── Observability ──────────────────────────────────────────────────────────
    log_level: str = Field("INFO", description="Python logging level.")

    # ── LangSmith (optional) ──────────────────────────────────────────────────
    langsmith_api_key: str | None = Field(None, description="LangSmith API key for tracing.")
    langsmith_project: str = Field("generic-upgrade-agent", description="LangSmith project name.")
    langchain_tracing_v2: bool = Field(False, description="Enable LangSmith tracing.")

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, v: str) -> str:
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in valid:
            raise ValueError(f"log_level must be one of {valid}, got '{v}'")
        return upper

    @field_validator("gemini_model")
    @classmethod
    def _validate_model(cls, v: str) -> str:
        known_models = {
            "gemini-1.5-pro",
            "gemini-1.5-flash",
            "gemini-2.0-flash-exp",
            "gemini-2.0-pro-exp",
        }
        if v not in known_models:
            logging.warning(
                "Model '%s' is not in the known model list %s — proceeding anyway.",
                v,
                known_models,
            )
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton ``Settings`` instance."""
    return Settings()  # type: ignore[call-arg]
