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
    op.add_column("product_reviews", sa.Column("seller_reply", sa.Text(), nullable=True))
    op.add_column(
        "product_reviews",
        sa.Column("seller_replied_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("product_reviews", sa.Column("seller_replied_by", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_product_reviews_seller_replied_by_users",
        "product_reviews",
        "users",
        ["seller_replied_by"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_product_reviews_seller_replied_by_users",
        "product_reviews",
        type_="foreignkey",
    )
    op.drop_column("product_reviews", "seller_replied_by")
    op.drop_column("product_reviews", "seller_replied_at")
    op.drop_column("product_reviews", "seller_reply")
