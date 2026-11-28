"""Compose versioned endpoint routers; no application or ML logic."""

from fastapi import APIRouter

from app.representation.api.v1.endpoints import (
    route_dataset,
    route_health,
    route_model,
    route_recommendation,
    route_training,
)

router = APIRouter()
router.include_router(route_health.router)
router.include_router(route_dataset.router)
router.include_router(route_training.router)
router.include_router(route_model.router)
router.include_router(route_recommendation.router)
