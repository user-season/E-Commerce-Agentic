"""Add durable admin dataset extraction jobs.

Revision ID: 0006
Revises: 0005
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "dataset_extraction_jobs",
        sa.Column("requested_by", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.String(length=80), nullable=False),
        sa.Column("lookback_days", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("stage", sa.String(length=40), nullable=False),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("error", sa.String(length=2000), nullable=True),
        sa.Column("events", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["requested_by"], ["users.id"], name="fk_dataset_extraction_jobs_requested_by_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_dataset_extraction_jobs"),
        sa.UniqueConstraint("dataset_id", name="uq_dataset_extraction_jobs_dataset_id"),
    )
    op.create_index(
        "ix_dataset_extraction_jobs_status_created_at",
        "dataset_extraction_jobs",
        ["status", "created_at"],
    )
    op.create_index("ix_dataset_extraction_jobs_requested_by", "dataset_extraction_jobs", ["requested_by"])
    op.create_index("ix_dataset_extraction_jobs_created_at", "dataset_extraction_jobs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_dataset_extraction_jobs_created_at", table_name="dataset_extraction_jobs")
    op.drop_index("ix_dataset_extraction_jobs_requested_by", table_name="dataset_extraction_jobs")
    op.drop_index("ix_dataset_extraction_jobs_status_created_at", table_name="dataset_extraction_jobs")
    op.drop_table("dataset_extraction_jobs")
