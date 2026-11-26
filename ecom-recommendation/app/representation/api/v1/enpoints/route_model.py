"""Model registry and active deployment HTTP endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.models import Models
from app.domain.errors import (
    ActiveModelDeletionForbidden,
    ActiveModelUnavailable,
    ModelArtifactInvalid,
    ModelNotFound,
    StorageUnavailable,
)
from app.representation.api.dependencies import get_models
from app.representation.api.v1.schemas import DeploymentUpdate
from app.representation.api.v1.security import require_api_key

router = APIRouter(dependencies=[Depends(require_api_key)])


@router.get("/models", tags=["models"])
def list_models(models: Annotated[Models, Depends(get_models)]) -> list[dict[str, object]]:
    return models.list()


@router.get("/models/{model_version}", tags=["models"])
def get_model(
    model_version: str, models: Annotated[Models, Depends(get_models)],
) -> dict[str, object]:
    try:
        return models.get(model_version)
    except ModelNotFound as exc:
        raise HTTPException(status_code=404, detail={"code": "model_not_found", "model_version": model_version}) from exc
    except ModelArtifactInvalid as exc:
        raise HTTPException(status_code=422, detail={"code": "model_artifact_invalid", "model_version": model_version}) from exc


@router.delete("/models/{model_version}", status_code=status.HTTP_204_NO_CONTENT, tags=["models"])
def delete_model(
    model_version: str, models: Annotated[Models, Depends(get_models)],
) -> None:
    try:
        models.delete(model_version)
    except ModelNotFound as exc:
        raise HTTPException(
            status_code=404, detail={"code": "model_not_found", "model_version": model_version},
        ) from exc
    except ActiveModelDeletionForbidden as exc:
        raise HTTPException(
            status_code=409, detail={"code": "model_currently_active", "model_version": model_version},
        ) from exc
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "model_storage_unavailable"}) from exc


@router.get("/deployments/active", tags=["deployments"])
def get_active_deployment(models: Annotated[Models, Depends(get_models)]) -> dict[str, object]:
    try:
        return models.active()
    except ActiveModelUnavailable as exc:
        raise HTTPException(status_code=404, detail={"code": "active_model_not_found"}) from exc


@router.put("/deployments/active", tags=["deployments"])
def set_active_deployment(
    payload: DeploymentUpdate, models: Annotated[Models, Depends(get_models)],
) -> dict[str, object]:
    try:
        return models.activate(payload.model_version)
    except ModelNotFound as exc:
        raise HTTPException(status_code=404, detail={"code": "model_not_found", "model_version": payload.model_version}) from exc
    except ModelArtifactInvalid as exc:
        raise HTTPException(status_code=422, detail={"code": "model_artifact_invalid", "model_version": payload.model_version}) from exc
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "deployment_storage_unavailable"}) from exc
