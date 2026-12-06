"""Add user feedback columns to assistant_turn_metrics and allow admin assistant mode.

Revision ID: 0013
Revises: 0012
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = {col["name"] for col in inspector.get_columns("assistant_turn_metrics")}

    if "user_feedback" not in cols:
        op.add_column(
            "assistant_turn_metrics",
            sa.Column("user_feedback", sa.String(length=10), nullable=True),
        )
    if "feedback_note" not in cols:
        op.add_column(
            "assistant_turn_metrics",
            sa.Column("feedback_note", sa.String(length=500), nullable=True),
        )

    if bind.dialect.name == "postgresql":
        op.execute(
            "ALTER TABLE assistant_conversations DROP CONSTRAINT IF EXISTS ck_assistant_conversations_mode"
        )
        op.execute(
            "ALTER TABLE assistant_conversations ADD CONSTRAINT ck_assistant_conversations_mode "
            "CHECK (mode IN ('customer', 'seller', 'admin'))"
        )
        op.execute(
            "ALTER TABLE assistant_turn_metrics DROP CONSTRAINT IF EXISTS ck_assistant_turn_metrics_mode"
        )
        op.execute(
            "ALTER TABLE assistant_turn_metrics ADD CONSTRAINT ck_assistant_turn_metrics_mode "
            "CHECK (mode IN ('customer', 'seller', 'admin'))"
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = {col["name"] for col in inspector.get_columns("assistant_turn_metrics")}
    if "feedback_note" in cols:
        op.drop_column("assistant_turn_metrics", "feedback_note")
    if "user_feedback" in cols:
        op.drop_column("assistant_turn_metrics", "user_feedback")
