"""Public liveness, readiness, and dependency health endpoints."""

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from app.application.models import Models
from app.bootstrap import _stores
from app.core.config import Settings
from app.domain.errors import ActiveModelUnavailable
from app.representation.api.dependencies import get_models

router = APIRouter(tags=["health"])
WORKER_HEARTBEAT_TTL_SECONDS = 30


@router.get("/health/live")
def liveness() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/health/ready")
def readiness(models: Annotated[Models, Depends(get_models)]) -> dict[str, str]:
    try:
        models.active()
    except ActiveModelUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not_ready", "reason": "No active recommendation model is configured."},
        ) from exc
    return {"status": "ready"}


@router.get("/health/details")
def health_details() -> dict[str, Any]:
    settings = Settings()
    db_status = "active"
    db_latency_ms: float | None = 0.0
    worker_status = "active" if settings.training_execution == "background" else "unavailable"
    worker_last_seen: str | None = None

    if settings.storage_backend == "minio":
        try:
            _, training_store = _stores()
            ping = getattr(training_store, "ping_database", None)
            if callable(ping):
                db_latency_ms = float(ping())
                db_status = "active"
            else:
                db_status = "unavailable"
                db_latency_ms = None

            if settings.training_execution == "worker":
                get_hb = getattr(training_store, "get_latest_worker_heartbeat", None)
                heartbeat = get_hb() if callable(get_hb) else None
                if heartbeat and heartbeat.get("last_seen_at"):
                    worker_last_seen = str(heartbeat["last_seen_at"])
                    seen_at = datetime.fromisoformat(worker_last_seen)
                    if seen_at.tzinfo is None:
                        seen_at = seen_at.replace(tzinfo=timezone.utc)
                    if datetime.now(timezone.utc) - seen_at <= timedelta(seconds=WORKER_HEARTBEAT_TTL_SECONDS):
                        worker_status = "active"
        except (SQLAlchemyError, ValueError, OSError):
            db_status = "unavailable"
            db_latency_ms = None
            if settings.training_execution == "worker":
                worker_status = "unavailable"

    return {
        "database": {"status": db_status, "latency_ms": db_latency_ms},
        "worker": {"status": worker_status, "last_seen_at": worker_last_seen},
    }
