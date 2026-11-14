"""Environment configuration; secrets are never included in response payloads."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.mlops", extra="ignore")

    artifact_dir: Path = Path("artifacts")
    model_version: str | None = None
    api_key: SecretStr = Field(min_length=32)
    max_model_age_hours: int = Field(default=168, ge=1)
    # mlflow_tracking_uri: str = Field(default="http://127.0.0.1:5000")
    