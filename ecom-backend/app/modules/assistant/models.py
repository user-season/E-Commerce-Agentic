"""SQLAlchemy models for AI assistant conversations and messages."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin

_JSONB_COMPAT = JSON().with_variant(JSONB(), "postgresql")
_BIGINT_COMPAT = BigInteger().with_variant(Integer(), "sqlite")


class AssistantConversation(Base, IdMixin, TimestampMixin):
    __tablename__ = "assistant_conversations"
    __table_args__ = (
        CheckConstraint("mode IN ('customer', 'seller', 'admin')", name="mode"),
        Index(
            "ix_assistant_conversations_owner_mode_updated",
            "owner_id",
            "mode",
            "updated_at",
        ),
    )

    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    mode: Mapped[str] = mapped_column(
        String(20),
        default="customer",
        server_default="customer",
        nullable=False,
    )
    state: Mapped[dict[str, Any]] = mapped_column(
        _JSONB_COMPAT,
        default=dict,
        server_default="{}",
        nullable=False,
    )


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="role"),
        Index("ix_assistant_messages_conversation_id_id", "conversation_id", "id"),
    )

    id: Mapped[int] = mapped_column(_BIGINT_COMPAT, primary_key=True, autoincrement=True)
    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("assistant_conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class AssistantTurnMetric(Base, IdMixin):
    __tablename__ = "assistant_turn_metrics"
    __table_args__ = (
        CheckConstraint("mode IN ('customer', 'seller', 'admin')", name="mode"),
        CheckConstraint("status IN ('ok', 'error')", name="status"),
        Index("ix_assistant_turn_metrics_created_at", "created_at"),
        Index(
            "ix_assistant_turn_metrics_mode_status_created",
            "mode",
            "status",
            "created_at",
        ),
        Index("ix_assistant_turn_metrics_owner_created", "owner_id", "created_at"),
    )

    trace_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    conversation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("assistant_conversations.id", ondelete="SET NULL"),
        nullable=True,
    )
    owner_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    mode: Mapped[str] = mapped_column(
        String(20),
        default="customer",
        server_default="customer",
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="ok",
        server_default="ok",
        nullable=False,
    )
    error_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    model: Mapped[str] = mapped_column(String(100), default="", server_default="", nullable=False)
    prompt_version: Mapped[str] = mapped_column(
        String(40), default="", server_default="", nullable=False
    )
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    tool_rounds: Mapped[int] = mapped_column(
        SmallInteger, default=0, server_default="0", nullable=False
    )
    tools_used: Mapped[list[str]] = mapped_column(
        _JSONB_COMPAT,
        default=list,
        server_default="[]",
        nullable=False,
    )
    tool_errors: Mapped[int] = mapped_column(
        SmallInteger, default=0, server_default="0", nullable=False
    )
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    output_tokens: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    cached_tokens: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    products_returned: Mapped[int] = mapped_column(
        SmallInteger, default=0, server_default="0", nullable=False
    )
    shops_returned: Mapped[int] = mapped_column(
        SmallInteger, default=0, server_default="0", nullable=False
    )
    user_feedback: Mapped[str | None] = mapped_column(String(10), nullable=True)
    feedback_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
