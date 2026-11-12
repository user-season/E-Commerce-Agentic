from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    APP_NAME: str = "NAOH API"
    APP_ENV: Literal["development", "test", "production"] = "development"
    DATABASE_URL: str = "postgresql+psycopg://ecommerce_user:change-me@localhost:5432/ecommerce_db"
    RECOMMENDER_DATABASE_URL: str | None = None
    JWT_SECRET: str = "local-only-change-me-before-production-0123456789"
    JWT_EXPIRE_MINUTES: int = Field(default=60, ge=1, le=10080)
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]


@lru_cache

def get_settings() -> Settings:
    settings = Settings()
    if settings.APP_ENV == "production":
        if (len(settings.JWT_SECRET) < 32 or settings.JWT_SECRET.startswith(("local-only", "replace-with", "test-only"))):
            raise RuntimeError("Set a strong JWT_SECRET before starting production")
        if "change-me" in settings.DATABASE_URL:
            raise RuntimeError("Set a secure DATABASE_URL before starting production")
    return settings
