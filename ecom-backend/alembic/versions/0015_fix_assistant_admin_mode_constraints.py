"""Drop stale double-prefixed mode check constraints blocking admin assistant mode.

Revision ID: 0015
Revises: 0014
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    ("assistant_conversations", "ck_assistant_conversations_mode"),
    ("assistant_turn_metrics", "ck_assistant_turn_metrics_mode"),
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # 0008/0009 named check constraints without op.f(), so MetaData naming_convention
    # prefixed them twice (ck_<table>_ck_<table>_mode) and 0013 missed dropping them.
    for table, canonical in _TABLES:
        double_prefixed = f"ck_{table}_{canonical}"
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {double_prefixed}")
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {canonical}")
        op.execute(
            f"ALTER TABLE {table} ADD CONSTRAINT {canonical} "
            "CHECK (mode IN ('customer', 'seller', 'admin'))"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    for table, canonical in _TABLES:
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {canonical}")
        op.execute(
            f"ALTER TABLE {table} ADD CONSTRAINT {canonical} "
            "CHECK (mode IN ('customer', 'seller'))"
        )
