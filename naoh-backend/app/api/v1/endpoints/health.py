from fastapi import APIRouter
from sqlalchemy import text

from app.db.session import DbSession

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health():
    return {"status": "ok", "service": "naoh-api"}


@router.get("/health/ready")
async def ready(db: DbSession):
    await db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "ok"}
