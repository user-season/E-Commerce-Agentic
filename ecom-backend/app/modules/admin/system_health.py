from time import perf_counter
from typing import Literal

import httpx
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import SessionLocal


class ServiceHealth(BaseModel):
    id: str
    label: str
    status: Literal["active", "unavailable", "unknown"]
    latency_ms: float | None = None


class SystemHealth(BaseModel):
    services: list[ServiceHealth]


def probe_service(url: str, timeout: float) -> bool:
    try:
        response = httpx.get(url, timeout=timeout)
        return response.is_success
    except httpx.HTTPError:
        return False


def get_system_health() -> SystemHealth:
    settings = get_settings()
    services = [ServiceHealth(id="backend", label="FastAPI Backend REST API", status="active")]
    started_at = perf_counter()
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        postgres_status = "active"
    except SQLAlchemyError:
        postgres_status = "unavailable"
    services.append(ServiceHealth(
        id="postgres",
        label="PostgreSQL Database",
        status=postgres_status,
        latency_ms=round((perf_counter() - started_at) * 1000, 2),
    ))

    checks = (
        ("agent", "AI Agent API", "http://agent:8002/health"),
        ("recommendation", "Recommendation API", f"{settings.RECOMMENDATION_BASE_URL.rstrip('/')}/api/v1/health/ready"),
        ("minio", "MinIO Object Storage", "http://minio:9000/minio/health/live"),
    )
    for service_id, label, url in checks:
        started_at = perf_counter()
        status = "active" if probe_service(url, 2.0) else "unavailable"
        services.append(ServiceHealth(
            id=service_id,
            label=label,
            status=status,
            latency_ms=round((perf_counter() - started_at) * 1000, 2),
        ))

    services.extend([
        ServiceHealth(id="recommendation_postgres", label="Recommendation PostgreSQL", status="unknown"),
        ServiceHealth(id="recommendation_worker", label="Recommendation Worker", status="unknown"),
    ])
    return SystemHealth(services=services)
