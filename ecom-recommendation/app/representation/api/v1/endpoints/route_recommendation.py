"""Recommendation serving HTTP endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.models import Models
from app.domain.errors import ActiveModelUnavailable
from app.representation.api.dependencies import get_models
from app.representation.api.v1.schemas import (
    RecommendationRequest,
    RecommendationResponse,
)
from app.representation.api.v1.security import require_api_key

router = APIRouter(tags=["recommendations"], dependencies=[Depends(require_api_key)])


@router.post("/recommendations", response_model=RecommendationResponse)
def recommend(
    payload: RecommendationRequest, models: Annotated[Models, Depends(get_models)],
) -> RecommendationResponse:
    try:
        result = models.recommend(
            [str(product_id) for product_id in payload.seed_product_ids],
            [str(product_id) for product_id in payload.exclude_product_ids],
            payload.limit,
        )
        return RecommendationResponse.model_validate(result)
    except ActiveModelUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not_ready", "code": "model_unavailable", "message": "No active recommendation model is configured."},
        ) from exc
