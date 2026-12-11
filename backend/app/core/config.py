from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


# config.py is at <project root>/backend/app/core/config.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DocuMind"
    debug: bool = False
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "documind"
    db_user: str = "postgres"
    db_password: SecretStr


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance."""
    return Settings()
