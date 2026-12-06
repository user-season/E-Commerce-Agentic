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


def probe_json(url: str, timeout: float) -> dict | None:
    try:
        response = httpx.get(url, timeout=timeout)
        if not response.is_success:
            return None
        payload = response.json()
        return payload if isinstance(payload, dict) else None
    except (httpx.HTTPError, ValueError):
        return None


def _normalize_status(raw: object) -> Literal["active", "unavailable", "unknown"]:
    if raw == "active":
        return "active"
    return "unavailable"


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

    rec_base = settings.RECOMMENDATION_BASE_URL.rstrip("/")
    checks = (
        ("agent", "AI Agent API", "http://agent:8002/health"),
        ("recommendation", "Recommendation API", f"{rec_base}/api/v1/health/ready"),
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

    rec_details_start = perf_counter()
    rec_details = probe_json(f"{rec_base}/api/v1/health/details", 2.0)
    rec_details_latency = round((perf_counter() - rec_details_start) * 1000, 2)
    if rec_details is not None:
        db_info = rec_details.get("database") if isinstance(rec_details.get("database"), dict) else {}
        worker_info = rec_details.get("worker") if isinstance(rec_details.get("worker"), dict) else {}
        rec_db_latency = db_info.get("latency_ms")
        services.extend([
            ServiceHealth(
                id="recommendation_postgres",
                label="Recommendation PostgreSQL",
                status=_normalize_status(db_info.get("status")),
                latency_ms=float(rec_db_latency) if isinstance(rec_db_latency, (int, float)) else rec_details_latency,
            ),
            ServiceHealth(
                id="recommendation_worker",
                label="Recommendation Worker",
                status=_normalize_status(worker_info.get("status")),
                latency_ms=rec_details_latency,
            ),
        ])
    else:
        services.extend([
            ServiceHealth(
                id="recommendation_postgres",
                label="Recommendation PostgreSQL",
                status="unavailable",
                latency_ms=rec_details_latency,
            ),
            ServiceHealth(
                id="recommendation_worker",
                label="Recommendation Worker",
                status="unavailable",
                latency_ms=rec_details_latency,
            ),
        ])
    return SystemHealth(services=services)
