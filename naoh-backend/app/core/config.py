from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "NAOH API"
    app_env: str = "development"
    debug: bool = False
    database_url: str = "postgresql+asyncpg://naoh:naoh_dev_password@localhost:5433/naoh"
    cors_origins: list[str] = ["http://localhost:5173"]

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
