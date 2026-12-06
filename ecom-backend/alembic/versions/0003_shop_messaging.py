"""Add persistent shop conversations and messages.

Revision ID: 0003
Revises: 0002
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "shop_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("shop_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["users.id"], name="fk_shop_conversations_customer_id_users"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], name="fk_shop_conversations_shop_id_shops"),
        sa.PrimaryKeyConstraint("id", name="pk_shop_conversations"),
        sa.UniqueConstraint("shop_id", "customer_id", name="uq_shop_conversations_shop_id"),
    )
    op.create_index("ix_shop_conversations_shop_id", "shop_conversations", ["shop_id"])
    op.create_index("ix_shop_conversations_customer_id", "shop_conversations", ["customer_id"])
    op.create_table(
        "shop_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["shop_conversations.id"], ondelete="CASCADE", name="fk_shop_messages_conversation_id_shop_conversations"),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], name="fk_shop_messages_sender_id_users"),
        sa.PrimaryKeyConstraint("id", name="pk_shop_messages"),
    )
    op.create_index("ix_shop_messages_conversation_id", "shop_messages", ["conversation_id"])
    op.create_index("ix_shop_messages_sender_id", "shop_messages", ["sender_id"])


def downgrade() -> None:
    # Preserve conversation history if a downgrade is requested.
    pass
