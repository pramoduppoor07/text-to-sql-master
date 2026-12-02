"""Application settings, loaded from the environment / .env (prefix TEXT2SQL_)."""
from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TEXT2SQL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- LLM ---
    model: str = "groq:openai/gpt-oss-120b"
    temperature: float = 0.0
    groq_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GROQ_API_KEY", "TEXT2SQL_GROQ_API_KEY"),
    )
    groq_base_url: str = "https://api.groq.com/openai/v1"

    # --- Database ---
    database_path: Path = PROJECT_ROOT / "data" / "store.db"

    # --- Agent behaviour ---
    max_attempts: int = 3
    row_limit: int = 100
    query_timeout_seconds: float = 10.0

    @property
    def resolved_database_path(self) -> Path:
        return Path(self.database_path).resolve()


settings = Settings()
