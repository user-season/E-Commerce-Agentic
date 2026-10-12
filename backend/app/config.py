import os
from dataclasses import dataclass


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Commerce Platform API")
    app_env: str = os.getenv("APP_ENV", "development")
    database_host: str = os.getenv("POSTGRES_HOST", "localhost")
    database_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    database_name: str = os.getenv("POSTGRES_DB", "ecommerce_streaming")
    database_user: str = os.getenv("POSTGRES_USER", "app")
    database_password: str = os.getenv("POSTGRES_PASSWORD", "app")
    database_pool_min: int = int(os.getenv("DATABASE_POOL_MIN", "1"))
    database_pool_max: int = int(os.getenv("DATABASE_POOL_MAX", "10"))
    schema_path: str = os.getenv("COMMERCE_SCHEMA_PATH", "/app/schema.sql")
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me-in-production")
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = int(os.getenv("ACCESS_TOKEN_MINUTES", "30"))
    refresh_token_days: int = int(os.getenv("REFRESH_TOKEN_DAYS", "14"))
    cors_origins: tuple[str, ...] = tuple(
        _split_csv(os.getenv("CORS_ALLOW_ORIGINS", "http://localhost:5173"))
    )
    kafka_bootstrap_servers: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "")
    kafka_topic: str = os.getenv("KAFKA_TOPIC", "transaction_events")
    agent_service_url: str = os.getenv("AGENT_SERVICE_URL", "http://agent-service:8010").rstrip("/")
    agent_timeout_seconds: float = float(os.getenv("AGENT_TIMEOUT_SECONDS", "12"))
    bootstrap_demo_data: bool = os.getenv("BOOTSTRAP_DEMO_DATA", "false").lower() == "true"
    bootstrap_admin_email: str = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "")
    bootstrap_admin_password: str = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    bootstrap_seller_email: str = os.getenv("BOOTSTRAP_SELLER_EMAIL", "")
    bootstrap_seller_password: str = os.getenv("BOOTSTRAP_SELLER_PASSWORD", "")
    bootstrap_customer_email: str = os.getenv("BOOTSTRAP_CUSTOMER_EMAIL", "")
    bootstrap_customer_password: str = os.getenv("BOOTSTRAP_CUSTOMER_PASSWORD", "")


settings = Settings()
