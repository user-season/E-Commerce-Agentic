"""Add seller reply columns to product_reviews.

Revision ID: 0010
Revises: 0009
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("product_reviews") as batch_op:
        batch_op.add_column(sa.Column("seller_reply", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("seller_replied_at", sa.DateTime(timezone=True), nullable=True),
        )
        batch_op.add_column(sa.Column("seller_replied_by", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            "fk_product_reviews_seller_replied_by_users",
            "users",
            ["seller_replied_by"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("product_reviews") as batch_op:
        batch_op.drop_constraint(
            "fk_product_reviews_seller_replied_by_users",
            type_="foreignkey",
        )
        batch_op.drop_column("seller_replied_by")
        batch_op.drop_column("seller_replied_at")
        batch_op.drop_column("seller_reply")
