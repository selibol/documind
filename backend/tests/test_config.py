import pytest
from pydantic import SecretStr, ValidationError

from backend.app.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_settings_read_environment_variables(monkeypatch):
    monkeypatch.setenv("APP_NAME", "Test DocuMind")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("DB_HOST", "db.example.test")
    monkeypatch.setenv("DB_PORT", "6543")
    monkeypatch.setenv("DB_NAME", "test_db")
    monkeypatch.setenv("DB_USER", "test_user")
    monkeypatch.setenv("DB_PASSWORD", "test-secret")

    settings = get_settings()

    assert settings.app_name == "Test DocuMind"
    assert settings.debug is True
    assert settings.db_host == "db.example.test"
    assert settings.db_port == 6543
    assert settings.db_name == "test_db"
    assert settings.db_user == "test_user"
    assert isinstance(settings.db_password, SecretStr)
    assert settings.db_password.get_secret_value() == "test-secret"
    assert "test-secret" not in repr(settings)


def test_settings_use_defaults_when_not_overridden(monkeypatch):
    for name in (
        "APP_NAME",
        "DEBUG",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DB_PASSWORD", "required-for-construction")

    settings = Settings(_env_file=None)

    assert settings.app_name == "DocuMind"
    assert settings.debug is False
    assert settings.db_host == "localhost"
    assert settings.db_port == 5432
    assert settings.db_name == "documind"
    assert settings.db_user == "postgres"


def test_settings_require_password(monkeypatch):
    monkeypatch.delenv("DB_PASSWORD", raising=False)

    with pytest.raises(ValidationError, match="db_password"):
        Settings(_env_file=None)


def test_get_settings_is_cached(monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", "test-secret")

    first = get_settings()
    second = get_settings()

    assert first is second
