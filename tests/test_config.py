"""Tests for oshey.config.Settings / get_settings()."""

from __future__ import annotations

from oshey.config import Settings, get_settings


def test_defaults_are_safe_for_private_testing():
    settings = Settings(_env_file=None)
    assert settings.environment == "private"
    assert settings.database_url.startswith("sqlite")
    assert settings.is_sqlite is True


def test_no_secrets_hardcoded_in_defaults():
    settings = Settings(_env_file=None)
    assert settings.payout_partner_api_key == ""
    assert settings.chain_rpc_url == ""


def test_get_settings_is_cached_singleton():
    get_settings.cache_clear()
    a = get_settings()
    b = get_settings()
    assert a is b
    get_settings.cache_clear()


def test_environment_override_via_env_var(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "beta")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@host/db")
    settings = get_settings()
    assert settings.environment == "beta"
    assert settings.is_sqlite is False
    get_settings.cache_clear()
