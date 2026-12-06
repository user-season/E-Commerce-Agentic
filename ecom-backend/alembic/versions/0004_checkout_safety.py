"""Persist checkout idempotency and the accepted free-shipping policy.

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Additive DDL + unique index avoid recreating a table referenced by payments/shop_orders.
    op.add_column("orders", sa.Column("idempotency_key", sa.Uuid(), nullable=True))
    op.add_column("orders", sa.Column("checkout_request_hash", sa.String(64), nullable=True))
    op.add_column("orders", sa.Column("shipping_amount", sa.Numeric(18, 2), server_default="0", nullable=False))
    op.add_column("orders", sa.Column("shipping_policy", sa.String(30), server_default="FREE_SHIPPING", nullable=False))
    # Old orders never recorded a final shipping agreement; do not invent one.
    op.execute(sa.text("UPDATE orders SET shipping_policy = 'LEGACY_UNSPECIFIED'"))
    op.create_index("uq_orders_user_checkout_key", "orders", ["user_id", "idempotency_key"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_orders_user_checkout_key", table_name="orders")
    with op.batch_alter_table("orders") as batch:
        batch.drop_column("checkout_request_hash")
        batch.drop_column("idempotency_key")
        batch.drop_column("shipping_amount")
        batch.drop_column("shipping_policy")
