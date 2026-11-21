"""Recommendation service API application."""

from app.representation.api.v1.routes import router as v1_router
from fastapi import FastAPI


app = FastAPI(title="Product Recommendation", version="1.0.0")
app.include_router(v1_router, prefix="/api/v1")
