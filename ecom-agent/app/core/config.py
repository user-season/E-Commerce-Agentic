"""Environment configuration for the standalone customer assistant."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.agent", extra="ignore")

    OPENAI_API_BASE: str = ""
    OPENAI_API_KEY: SecretStr = Field(default=SecretStr(""))
    OPENAI_MODEL: str = ""
    OPENAI_FALLBACK_MODEL: str = ""
    OPENAI_TIMEOUT_SECONDS: float = Field(default=30, gt=0, le=120)
    OPENAI_MAX_RETRIES: int = Field(default=2, ge=0, le=5)

    BACKEND_API_URL: str = ""
    JWT_SECRET: SecretStr = Field(default=SecretStr(""))
    AGENT_API_KEY: SecretStr = Field(default=SecretStr(""))
    TRACE_LOG_PATH: Path | None = None
    TRACE_INCLUDE_TOOL_PAYLOADS: bool = False
    TRACE_MAX_TOOL_OUTPUT_CHARS: int = Field(default=16000, ge=1000, le=64000)
    EVAL_JUDGE_API_BASE: str = ""
    EVAL_JUDGE_API_KEY: SecretStr = Field(default=SecretStr(""))
    EVAL_JUDGE_MODEL: str = ""
    EVAL_JUDGE_TIMEOUT_SECONDS: float = Field(default=45, gt=0, le=180)
    BACKEND_TIMEOUT_SECONDS: float = Field(default=30, gt=0, le=60)
    BACKEND_MAX_RETRIES: int = Field(default=1, ge=0, le=5)
    METADATA_CACHE_TTL_SECONDS: float = Field(default=300, ge=0, le=3600)
    TURN_TIMEOUT_SECONDS: float = Field(default=90, gt=0, le=300)
    PROMPT_VERSION: str = "v2.0"
    ENABLE_INTENT_ROUTING: bool = False

    MAX_TOOL_ROUNDS: int = Field(default=5, ge=1, le=8)
    MAX_HISTORY_MESSAGES: int = Field(default=12, ge=2, le=40)
    SUMMARY_KEEP_RECENT: int = Field(default=8, ge=4, le=20)
    SUMMARY_BATCH_SIZE: int = Field(default=4, ge=2, le=12)
    RATE_LIMIT_REQUESTS: int = Field(default=30, ge=1, le=1000)
    RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1, le=3600)

    def validate_runtime(self) -> None:
        required = [
            ("OPENAI_API_KEY", self.OPENAI_API_KEY.get_secret_value()),
            ("OPENAI_MODEL", self.OPENAI_MODEL),
            ("BACKEND_API_URL", self.BACKEND_API_URL),
            ("JWT_SECRET", self.JWT_SECRET.get_secret_value()),
            ("AGENT_API_KEY", self.AGENT_API_KEY.get_secret_value()),
        ]
        missing = [name for name, value in required if not value.strip()]
        if missing:
            raise RuntimeError(f"Missing required runtime settings: {', '.join(missing)}")


@lru_cache
def get_settings() -> Settings:
    return Settings()
