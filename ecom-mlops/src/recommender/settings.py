"""Environment configuration; secrets are never included in response payloads."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RECOMMENDER_", extra="ignore")

    artifact_dir: Path = Path("artifacts")
    model_version: str | None = None
    api_key: SecretStr = Field(min_length=32)
    max_model_age_hours: int = Field(default=168, ge=1)
