"""Tests for the Settings configuration."""

from __future__ import annotations

import os
import pytest
from pydantic import ValidationError

from upgrade_agent.config import Settings


class TestSettings:
    def test_requires_gemini_api_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # Ensure GEMINI_API_KEY is not set in the environment
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        # Without a key, Settings() should raise (missing required field)
        with pytest.raises(Exception):
            Settings()  # type: ignore[call-arg]

    def test_valid_settings(self) -> None:
        s = Settings(gemini_api_key="test-key-abc")  # type: ignore
        assert s.gemini_api_key == "test-key-abc"
        assert s.gemini_model == "gemini-1.5-pro"
        assert s.dry_run is False
        assert s.log_level == "INFO"

    def test_invalid_log_level(self) -> None:
        with pytest.raises(ValidationError):
            Settings(gemini_api_key="key", log_level="VERBOSE")  # type: ignore

    def test_log_level_normalised_to_upper(self) -> None:
        s = Settings(gemini_api_key="key", log_level="debug")  # type: ignore
        assert s.log_level == "DEBUG"

    def test_max_repo_size_positive(self) -> None:
        with pytest.raises(ValidationError):
            Settings(gemini_api_key="key", max_repo_size_mb=0)  # type: ignore

    def test_dry_run_default_false(self) -> None:
        s = Settings(gemini_api_key="key")  # type: ignore
        assert s.dry_run is False
