"""Tests for environment configuration and settings validation."""

import pytest
from pydantic import ValidationError
from app.core.config import Settings


def test_default_settings() -> None:
    """Verify default configuration values."""
    settings = Settings()
    assert settings.APP_NAME == "AnalytIQ Backend"
    assert settings.API_V1_PREFIX == "/api/v1"
    assert settings.HOST == "0.0.0.0"
    assert settings.PORT == 8000
    assert "http://localhost:3000" in settings.CORS_ORIGINS


def test_cors_string_parsing() -> None:
    """Verify that comma-separated or JSON CORS string is correctly assembled into list."""
    settings = Settings(CORS_ORIGINS="http://localhost:3000, https://analytiq.vercel.app")
    assert "http://localhost:3000" in settings.CORS_ORIGINS
    assert "https://analytiq.vercel.app" in settings.CORS_ORIGINS


def test_invalid_log_level_raises_error() -> None:
    """Verify that an invalid log level fails Pydantic validation."""
    with pytest.raises(ValidationError):
        Settings(LOG_LEVEL="SUPER_VERBOSE_INVALID")
