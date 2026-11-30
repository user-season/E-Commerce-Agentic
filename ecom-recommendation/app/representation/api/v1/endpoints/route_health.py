"""Public liveness, readiness, and dependency health endpoints."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.models import Models
from app.bootstrap import get_dependency_health
from app.domain.errors import ActiveModelUnavailable
from app.representation.api.dependencies import get_models

router = APIRouter(tags=["health"])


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
    return get_dependency_health()
