from fastapi import APIRouter

from app.representation.api.v1.endpoints import (
    route_actions,
    route_guest,
    route_messages,
)

router = APIRouter()
router.include_router(route_messages.router, prefix="", tags=["Chat"])
router.include_router(route_guest.router, prefix="", tags=["Guest Chat"])
router.include_router(route_actions.router, prefix="", tags=["Chat Actions & Feedback"])
