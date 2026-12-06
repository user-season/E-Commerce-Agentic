from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.router import api_router
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.modules.assistant.gateway_router import close_shared_gateway_client
from app.modules.catalog.bm25_search import clear_bm25f_index_cache
from app.modules.catalog.embedding_cache import reset_query_embedding_cache
from app.modules.catalog.embedding_client import close_shared_embedding_http_client

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        yield
    finally:
        close_shared_embedding_http_client()
        reset_query_embedding_cache()
        clear_bm25f_index_cache()
        await close_shared_gateway_client()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="NAOH Marketplace REST API",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    allow_credentials=True,
)
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["System"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready", tags=["System"])
def ready() -> dict[str, str]:
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ready"}
