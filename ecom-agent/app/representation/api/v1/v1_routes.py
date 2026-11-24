from fastapi import APIRouter

from app.representation.api.v1.endpoints import route_messages

router = APIRouter()
router.include_router(route_messages.router, prefix="", tags=["Chat"])
