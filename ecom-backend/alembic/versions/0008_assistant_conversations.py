"""Add persistent AI assistant conversations and messages.

Revision ID: 0008
Revises: 0007
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    jsonb_compat = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
    bigint_compat = sa.BigInteger().with_variant(sa.Integer(), "sqlite")

    op.create_table(
        "assistant_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("mode", sa.String(length=20), server_default="customer", nullable=False),
        sa.Column("state", jsonb_compat, server_default="{}", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mode IN ('customer', 'seller')",
            name="ck_assistant_conversations_mode",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            ondelete="CASCADE",
            name="fk_assistant_conversations_owner_id_users",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_assistant_conversations"),
    )
    op.create_index(
        "ix_assistant_conversations_owner_id",
        "assistant_conversations",
        ["owner_id"],
    )
    op.create_index(
        "ix_assistant_conversations_owner_mode_updated",
        "assistant_conversations",
        ["owner_id", "mode", "updated_at"],
    )

    op.create_table(
        "assistant_messages",
        sa.Column("id", bigint_compat, autoincrement=True, nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('user', 'assistant')",
            name="ck_assistant_messages_role",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["assistant_conversations.id"],
            ondelete="CASCADE",
            name="fk_assistant_messages_conversation_id_assistant_conversations",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_assistant_messages"),
    )
    op.create_index(
        "ix_assistant_messages_conversation_id_id",
        "assistant_messages",
        ["conversation_id", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_assistant_messages_conversation_id_id", table_name="assistant_messages")
    op.drop_table("assistant_messages")
    op.drop_index(
        "ix_assistant_conversations_owner_mode_updated",
        table_name="assistant_conversations",
    )
    op.drop_index("ix_assistant_conversations_owner_id", table_name="assistant_conversations")
    op.drop_table("assistant_conversations")
