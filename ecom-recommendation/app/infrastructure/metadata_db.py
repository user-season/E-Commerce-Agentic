"""SQLAlchemy metadata database for datasets, jobs, models, and deployments."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


class DatasetRecord(Base):
    __tablename__ = "recommendation_datasets"

    dataset_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    object_key: Mapped[str] = mapped_column(String(512), unique=True)
    status: Mapped[str] = mapped_column(String(32))
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TrainingJobRecord(Base):
    __tablename__ = "recommendation_training_jobs"

    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    document: Mapped[dict[str, Any]] = mapped_column(JSON)


class ModelRecord(Base):
    __tablename__ = "recommendation_models"

    model_version: Mapped[str] = mapped_column(String(100), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(36), index=True)
    object_key: Mapped[str] = mapped_column(String(512), unique=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DeploymentRecord(Base):
    __tablename__ = "recommendation_deployments"

    environment: Mapped[str] = mapped_column(String(32), primary_key=True)
    document: Mapped[dict[str, Any]] = mapped_column(JSON)


class MetadataDatabase:
    """Own the metadata engine and initialize its isolated schema."""

    def __init__(self, url: str):
        engine_kwargs: dict[str, object] = {"future": True}
        if url == "sqlite+pysqlite:///:memory:":
            engine_kwargs.update({"connect_args": {"check_same_thread": False}, "poolclass": StaticPool})
        self.engine: Engine = create_engine(url, **engine_kwargs)
        Base.metadata.create_all(self.engine)

    def session(self) -> Session:
        return Session(self.engine)
