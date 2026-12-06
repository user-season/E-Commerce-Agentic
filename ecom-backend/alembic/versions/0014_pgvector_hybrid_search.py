"""Add pgvector extension and product_embeddings table for Hybrid Search.

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-30
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.execute(
            """
            CREATE TABLE IF NOT EXISTS product_embeddings (
                product_id UUID PRIMARY KEY REFERENCES products(id) ON DELETE CASCADE,
                model VARCHAR(120) NOT NULL,
                content_hash VARCHAR(64) NOT NULL,
                embedding vector(1536) NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        op.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_product_embeddings_hnsw
            ON product_embeddings
            USING hnsw (embedding vector_cosine_ops)
            """
        )
    else:
        op.create_table(
            "product_embeddings",
            sa.Column(
                "product_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("products.id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column("model", sa.String(120), nullable=False),
            sa.Column("content_hash", sa.String(64), nullable=False),
            sa.Column("embedding", sa.JSON(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("product_embeddings")
