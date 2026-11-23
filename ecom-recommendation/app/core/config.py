"""Environment configuration; secrets are never included in response payloads."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.recommendation", extra="ignore")

    artifact_dir: Path = Path("artifacts")
    model_version: str | None = None
    api_key: SecretStr = Field(min_length=32)
    max_model_age_hours: int = Field(default=168, ge=1)
    storage_backend: Literal["local", "minio"] = "local"
    training_execution: Literal["background", "worker"] = "background"
    recommendation_database_url: str = "sqlite+pysqlite:///artifacts/recommendation.db"
    minio_endpoint: str = "127.0.0.1:9000"
    minio_access_key: str | None = None
    minio_secret_key: SecretStr | None = None
    minio_bucket: str = "recommendation-artifacts"
    minio_secure: bool = False
    # mlflow_tracking_uri: str = Field(default="http://127.0.0.1:5000")
