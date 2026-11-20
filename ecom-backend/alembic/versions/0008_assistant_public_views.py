"""Expose narrowly scoped public catalog views to the assistant query role.

Revision ID: 0008
Revises: 0007
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

VIEWS = (
    "assistant_public_variants",
    "assistant_public_products",
    "assistant_product_metrics",
    "assistant_public_shops",
)


def upgrade() -> None:
    op.execute("""
        CREATE VIEW assistant_product_metrics AS
        WITH reviews AS (
            SELECT product_id, AVG(rating)::numeric AS average_rating, COUNT(*)::bigint AS review_count
            FROM product_reviews
            WHERE status = 'visible'
            GROUP BY product_id
        ), sales AS (
            SELECT oi.product_id, SUM(oi.quantity)::bigint AS sold_count
            FROM order_items oi
            JOIN shop_orders so ON so.id = oi.shop_order_id
            WHERE so.status = 'DELIVERED'
            GROUP BY oi.product_id
        )
        SELECT p.id AS product_id,
               COALESCE(r.average_rating, 0)::numeric AS average_rating,
               COALESCE(r.review_count, 0)::bigint AS review_count,
               COALESCE(s.sold_count, 0)::bigint AS sold_count
        FROM products p
        JOIN shops sh ON sh.id = p.shop_id
        JOIN categories c ON c.id = p.category_id
        LEFT JOIN reviews r ON r.product_id = p.id
        LEFT JOIN sales s ON s.product_id = p.id
        WHERE p.status = 'approved'
          AND c.is_active IS TRUE
          AND sh.status = 'active'
          AND sh.is_on_vacation IS FALSE
          AND EXISTS (
              SELECT 1 FROM product_variants v
              WHERE v.product_id = p.id AND v.is_active IS TRUE
          )
    """)
    op.execute("""
        CREATE VIEW assistant_public_shops AS
        SELECT id, name, slug, description, logo_url
        FROM shops
        WHERE status = 'active' AND is_on_vacation IS FALSE
    """)
    op.execute("""
        CREATE VIEW assistant_public_products AS
        SELECT p.id, p.shop_id, s.name AS shop_name, p.name, p.slug,
               p.category_id, c.name AS category_name, p.brand_id, b.name AS brand_name,
               p.description, prices.min_price, m.average_rating, m.review_count,
               m.sold_count, image.thumbnail_url, p.created_at
        FROM products p
        JOIN shops s ON s.id = p.shop_id
        JOIN categories c ON c.id = p.category_id
        LEFT JOIN brands b ON b.id = p.brand_id
        JOIN assistant_product_metrics m ON m.product_id = p.id
        LEFT JOIN LATERAL (
            SELECT MIN(v.price) AS min_price
            FROM product_variants v
            WHERE v.product_id = p.id AND v.is_active IS TRUE
        ) prices ON TRUE
        LEFT JOIN LATERAL (
            SELECT pi.url AS thumbnail_url
            FROM product_images pi
            WHERE pi.product_id = p.id
            ORDER BY pi.sort_order, pi.id
            LIMIT 1
        ) image ON TRUE
        WHERE p.status = 'approved'
          AND c.is_active IS TRUE
          AND s.status = 'active'
          AND s.is_on_vacation IS FALSE
          AND prices.min_price IS NOT NULL
    """)
    op.execute("""
        CREATE VIEW assistant_public_variants AS
        SELECT v.id, v.product_id, v.sku, v.price, v.attributes,
               COALESCE(i.quantity_on_hand - i.quantity_reserved, 0) AS available_quantity
        FROM product_variants v
        JOIN assistant_public_products p ON p.id = v.product_id
        LEFT JOIN inventories i ON i.variant_id = v.id
        WHERE v.is_active IS TRUE
    """)
    op.execute("""
        REVOKE ALL ON assistant_public_shops, assistant_public_products,
            assistant_public_variants, assistant_product_metrics FROM PUBLIC
    """)
    op.execute("""
        GRANT SELECT ON assistant_public_shops, assistant_public_products,
            assistant_public_variants, assistant_product_metrics TO assistant_query_reader
    """)


def downgrade() -> None:
    for view in VIEWS:
        op.execute(f"DROP VIEW IF EXISTS {view}")
