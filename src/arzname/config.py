"""Application settings, read from environment variables and the .env file."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None

    llm_provider: Literal["anthropic", "gemini"] = "anthropic"
    llm_model_extract: str = "claude-sonnet-5-5"
    llm_model_bulk: str = "claude-haiku-5-5"


@lru_cache
def get_settings() -> Settings:
    return Settings()
