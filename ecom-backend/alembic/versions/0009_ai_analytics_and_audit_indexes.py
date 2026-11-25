"""Add assistant turn telemetry metrics and audit log query indexes.

Revision ID: 0009
Revises: 0008
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    jsonb_compat = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

    op.create_table(
        "assistant_turn_metrics",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("trace_id", sa.String(length=64), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.Column("mode", sa.String(length=20), server_default="customer", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="ok", nullable=False),
        sa.Column("error_type", sa.String(length=80), nullable=True),
        sa.Column("model", sa.String(length=100), server_default="", nullable=False),
        sa.Column("prompt_version", sa.String(length=40), server_default="", nullable=False),
        sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("tool_rounds", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("tools_used", jsonb_compat, server_default="[]", nullable=False),
        sa.Column("tool_errors", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cached_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("products_returned", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("shops_returned", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mode IN ('customer', 'seller')",
            name="ck_assistant_turn_metrics_mode",
        ),
        sa.CheckConstraint(
            "status IN ('ok', 'error')",
            name="ck_assistant_turn_metrics_status",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["assistant_conversations.id"],
            ondelete="SET NULL",
            name=op.f("fk_assistant_turn_metrics_conversation_id_assistant_conversations"),
        ),

        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            ondelete="SET NULL",
            name="fk_assistant_turn_metrics_owner_id_users",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_assistant_turn_metrics"),
        sa.UniqueConstraint("trace_id", name="uq_assistant_turn_metrics_trace_id"),
    )
    op.create_index(
        "ix_assistant_turn_metrics_created_at",
        "assistant_turn_metrics",
        ["created_at"],
    )
    op.create_index(
        "ix_assistant_turn_metrics_mode_status_created",
        "assistant_turn_metrics",
        ["mode", "status", "created_at"],
    )
    op.create_index(
        "ix_assistant_turn_metrics_owner_created",
        "assistant_turn_metrics",
        ["owner_id", "created_at"],
    )

    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_index("ix_audit_logs_action_created_at", "audit_logs", ["action", "created_at"])
    op.create_index(
        "ix_audit_logs_entity_type_entity_id",
        "audit_logs",
        ["entity_type", "entity_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_logs_entity_type_entity_id", table_name="audit_logs")
    op.drop_index("ix_audit_logs_action_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_assistant_turn_metrics_owner_created", table_name="assistant_turn_metrics")
    op.drop_index(
        "ix_assistant_turn_metrics_mode_status_created",
        table_name="assistant_turn_metrics",
    )
    op.drop_index("ix_assistant_turn_metrics_created_at", table_name="assistant_turn_metrics")
    op.drop_table("assistant_turn_metrics")
