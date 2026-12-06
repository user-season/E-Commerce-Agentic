from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.backend", extra="ignore")

    APP_NAME: str = "NAOH API"
    APP_ENV: Literal["development", "test", "production"] = "development"
    DATABASE_URL: str = ""
    JWT_SECRET: str = ""
    JWT_EXPIRE_MINUTES: int = Field(default=60, ge=1, le=10080)
    AUTH_COOKIE_SECURE: bool | None = None
    GOOGLE_CLIENT_ID: str = ""
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    RECOMMENDATION_BASE_URL: str = Field(
        default="http://localhost:8001",
        validation_alias=AliasChoices("RECOMMENDATION_BASE_URL"),
    )
    RECOMMENDATION_API_KEY: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("RECOMMENDATION_API_KEY"),
    )
    AGENT_API_KEY: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("AGENT_API_KEY"),
    )
    AGENT_BASE_URL: str = Field(
        default="http://localhost:8002",
        validation_alias=AliasChoices("AGENT_BASE_URL"),
    )
    AGENT_TIMEOUT_SECONDS: float = Field(
        default=90.0, gt=0, le=300,
        validation_alias=AliasChoices("AGENT_TIMEOUT_SECONDS"),
    )
    RECOMMENDATION_TIMEOUT_SECONDS: float = Field(
        default=20.0, gt=0, le=300,
        validation_alias=AliasChoices("RECOMMENDATION_TIMEOUT_SECONDS"),
    )
    RECOMMENDATION_EXPORT_PAGE_SIZE: int = Field(
        default=1000, ge=1, le=5000,
        validation_alias=AliasChoices("RECOMMENDATION_EXPORT_PAGE_SIZE"),
    )
    RECOMMENDATION_MAX_PURCHASE_ROWS: int = Field(
        default=100_000, ge=1, le=500_000,
        validation_alias=AliasChoices("RECOMMENDATION_MAX_PURCHASE_ROWS"),
    )
    RECOMMENDATION_MAX_CATALOG_ROWS: int = Field(
        default=50_000, ge=1, le=200_000,
        validation_alias=AliasChoices("RECOMMENDATION_MAX_CATALOG_ROWS"),
    )
    RECOMMENDATION_MAX_PAYLOAD_BYTES: int = Field(
        default=50_000_000, ge=1_000_000, le=200_000_000,
        validation_alias=AliasChoices("RECOMMENDATION_MAX_PAYLOAD_BYTES"),
    )
    RECOMMENDATION_POLL_ATTEMPTS: int = Field(
        default=60, ge=1, le=600,
        validation_alias=AliasChoices("RECOMMENDATION_POLL_ATTEMPTS"),
    )
    RECOMMENDATION_POLL_INTERVAL_SECONDS: float = Field(
        default=5.0, ge=0, le=60,
        validation_alias=AliasChoices("RECOMMENDATION_POLL_INTERVAL_SECONDS"),
    )
    EMBEDDING_API_BASE: str = Field(
        default="",
        validation_alias=AliasChoices("EMBEDDING_API_BASE"),
    )
    EMBEDDING_API_KEY: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("EMBEDDING_API_KEY"),
    )
    EMBEDDING_MODEL: str = Field(
        default="qwen/qwen3-embedding-8b",
        validation_alias=AliasChoices("EMBEDDING_MODEL"),
    )
    EMBEDDING_DIMENSIONS: int = Field(
        default=1536, ge=64, le=4096,
        validation_alias=AliasChoices("EMBEDDING_DIMENSIONS"),
    )
    EMBEDDING_TIMEOUT_SECONDS: float = Field(
        default=30.0, gt=0, le=120,
        validation_alias=AliasChoices("EMBEDDING_TIMEOUT_SECONDS"),
    )
    EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS: float = Field(
        default=8.0, gt=0, le=60,
        validation_alias=AliasChoices("EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS"),
    )
    EMBEDDING_CACHE_MAX_ENTRIES: int = Field(
        default=2048, ge=0, le=50_000,
        validation_alias=AliasChoices("EMBEDDING_CACHE_MAX_ENTRIES"),
    )
    EMBEDDING_CACHE_TTL_SECONDS: float = Field(
        default=3600.0, ge=0, le=86_400,
        validation_alias=AliasChoices("EMBEDDING_CACHE_TTL_SECONDS"),
    )
    EMBEDDING_POOL_MAX_CONNECTIONS: int = Field(
        default=30, ge=1, le=200,
        validation_alias=AliasChoices("EMBEDDING_POOL_MAX_CONNECTIONS"),
    )
    EMBEDDING_POOL_MAX_KEEPALIVE: int = Field(
        default=15, ge=0, le=100,
        validation_alias=AliasChoices("EMBEDDING_POOL_MAX_KEEPALIVE"),
    )
    EMBEDDING_POOL_KEEPALIVE_EXPIRY: float = Field(
        default=30.0, gt=0, le=300,
        validation_alias=AliasChoices("EMBEDDING_POOL_KEEPALIVE_EXPIRY"),
    )


_PLACEHOLDER_PREFIXES = ("local-only", "replace-with", "test-only")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    jwt_secret = settings.JWT_SECRET.strip()
    if settings.APP_ENV != "test" and len(jwt_secret) < 32:
        raise RuntimeError("Set a JWT_SECRET of at least 32 characters")
    if settings.APP_ENV == "production":
        if jwt_secret.startswith(_PLACEHOLDER_PREFIXES):
            raise RuntimeError("Set a strong JWT_SECRET before starting production")
        rec_key = settings.RECOMMENDATION_API_KEY.get_secret_value().strip()
        if len(rec_key) < 32 or rec_key.startswith(_PLACEHOLDER_PREFIXES):
            raise RuntimeError("Set a strong RECOMMENDATION_API_KEY before starting production")
        agent_key = settings.AGENT_API_KEY.get_secret_value().strip()
        if len(agent_key) < 32 or agent_key.startswith(_PLACEHOLDER_PREFIXES):
            raise RuntimeError("Set a strong AGENT_API_KEY before starting production")
    return settings
