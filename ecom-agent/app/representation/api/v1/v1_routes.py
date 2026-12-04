from fastapi import APIRouter, Depends

from app.representation.api.dependencies import require_agent_api_key
from app.representation.api.v1.endpoints import (
    route_actions,
    route_messages,
)

router = APIRouter(dependencies=[Depends(require_agent_api_key)])
router.include_router(route_messages.router, prefix="", tags=["Chat"])
router.include_router(route_actions.router, prefix="", tags=["Chat Actions & Feedback"])
