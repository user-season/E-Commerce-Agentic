"""Read-only snapshot extraction from the marketplace PostgreSQL schema."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import create_engine, text

from recommender.domain import Dataset, Interaction, Product

_PRODUCTS_SQL = text(
    """
    SELECT DISTINCT p.id::text AS product_id, p.name,
           COALESCE(p.description, '') AS description,
           c.name AS category, COALESCE(b.name, '') AS brand
    FROM products AS p
    JOIN categories AS c ON c.id = p.category_id
    JOIN shops AS s ON s.id = p.shop_id
    LEFT JOIN brands AS b ON b.id = p.brand_id
    WHERE p.status = 'approved'
      AND c.is_active IS TRUE
      AND s.status = 'active'
      AND s.is_on_vacation IS FALSE
      AND EXISTS (
          SELECT 1
          FROM product_variants AS v
          JOIN inventories AS i ON i.variant_id = v.id
          WHERE v.product_id = p.id
            AND v.is_active IS TRUE
            AND i.quantity_on_hand > i.quantity_reserved
      )
    ORDER BY product_id
    """
)

_INTERACTIONS_SQL = text(
    """
    SELECT user_id, product_id, occurred_at, weight
    FROM (
        SELECT o.user_id::text AS user_id,
               oi.product_id::text AS product_id,
               COALESCE(delivered.changed_at, so.updated_at) AS occurred_at,
               1.0::double precision AS weight
        FROM shop_orders AS so
        JOIN orders AS o ON o.id = so.order_id
        JOIN order_items AS oi ON oi.shop_order_id = so.id
        LEFT JOIN LATERAL (
            SELECT h.changed_at
            FROM order_status_histories AS h
            WHERE h.shop_order_id = so.id AND h.new_status = 'DELIVERED'
            ORDER BY h.changed_at ASC
            LIMIT 1
        ) AS delivered ON TRUE
        WHERE so.status = 'DELIVERED'
          AND COALESCE(delivered.changed_at, so.updated_at) >= :cutoff

        UNION ALL

        SELECT w.user_id::text AS user_id,
               w.product_id::text AS product_id,
               w.created_at AS occurred_at,
               0.5::double precision AS weight
        FROM wishlists AS w
        WHERE w.created_at >= :cutoff
    ) AS events
    ORDER BY occurred_at, user_id, product_id
    """
)


def extract_dataset(database_url: str, *, lookback_days: int = 180) -> Dataset:
    """Load eligible products and recent purchase/wishlist events consistently."""
    if isinstance(lookback_days, bool) or not isinstance(lookback_days, int) or lookback_days <= 0:
        raise ValueError("lookback_days must be a positive integer")

    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            # Must be the first command on this connection, before autobegin.
            connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            connection.exec_driver_sql("SET LOCAL statement_timeout = '30s'")
            captured_at = connection.execute(text("SELECT transaction_timestamp()")).scalar_one()
            cutoff = captured_at - timedelta(days=lookback_days)
            product_rows = connection.execute(_PRODUCTS_SQL).mappings().all()
            interaction_rows = (
                connection.execute(_INTERACTIONS_SQL, {"cutoff": cutoff}).mappings().all()
            )

            products = tuple(
                Product(
                    product_id=row["product_id"],
                    name=row["name"],
                    description=row["description"],
                    category=row["category"],
                    brand=row["brand"],
                )
                for row in product_rows
            )
            eligible_ids = {product.product_id for product in products}
            interactions = tuple(
                Interaction(
                    user_id=row["user_id"],
                    product_id=row["product_id"],
                    occurred_at=row["occurred_at"],
                    weight=float(row["weight"]),
                )
                for row in interaction_rows
                if row["product_id"] in eligible_ids and row["occurred_at"] <= captured_at
            )
            return Dataset(
                products=products,
                interactions=interactions,
                captured_at=captured_at,
            )
    finally:
        engine.dispose()
