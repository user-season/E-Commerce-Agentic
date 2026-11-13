from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    APP_NAME: str = "NAOH API"
    APP_ENV: Literal["development", "test", "production"] = "development"
    DATABASE_URL: str = "postgresql+psycopg://ecommerce_user:change-me@localhost:5432/ecommerce_db"
    JWT_SECRET: str = "local-only-change-me-before-production-0123456789"
    JWT_EXPIRE_MINUTES: int = Field(default=60, ge=1, le=10080)
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]
    MLOPS_BASE_URL: str = "http://localhost:8001"
    MLOPS_API_KEY: SecretStr = Field(default=SecretStr(""))
    MLOPS_TIMEOUT_SECONDS: float = Field(default=20.0, gt=0, le=300)
    MLOPS_EXPORT_PAGE_SIZE: int = Field(default=1000, ge=1, le=5000)
    MLOPS_MAX_PURCHASE_ROWS: int = Field(default=100_000, ge=1, le=500_000)
    MLOPS_MAX_CATALOG_ROWS: int = Field(default=50_000, ge=1, le=200_000)
    MLOPS_MAX_PAYLOAD_BYTES: int = Field(default=50_000_000, ge=1_000_000, le=200_000_000)
    MLOPS_POLL_ATTEMPTS: int = Field(default=60, ge=1, le=600)
    MLOPS_POLL_INTERVAL_SECONDS: float = Field(default=5.0, ge=0, le=60)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.APP_ENV == "production":
        if len(settings.JWT_SECRET) < 32 or settings.JWT_SECRET.startswith(
            ("local-only", "replace-with", "test-only")
        ):
            raise RuntimeError("Set a strong JWT_SECRET before starting production")
        if "change-me" in settings.DATABASE_URL:
            raise RuntimeError("Set a secure DATABASE_URL before starting production")
        if not settings.MLOPS_API_KEY.get_secret_value():
            raise RuntimeError("Set MLOPS_API_KEY before starting production")
    return settings
