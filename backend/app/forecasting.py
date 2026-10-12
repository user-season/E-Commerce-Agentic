def fetch_seller_forecasts(cursor, store_id: int, limit: int = 100) -> list[dict]:
    cursor.execute(
        """
        WITH latest AS (
            SELECT DISTINCT ON (variant_id,horizon_days)
                   variant_id,horizon_days,predicted_units,lower_bound,upper_bound,
                   recommended_restock,days_until_stockout,model_name,model_version,forecast_date
            FROM demand_forecasts
            WHERE store_id=%s
            ORDER BY variant_id,horizon_days,created_at DESC
        ), sales AS (
            SELECT oi.variant_id,SUM(oi.quantity)::NUMERIC AS units_30d
            FROM order_items oi JOIN orders o ON o.id=oi.order_id
            WHERE o.store_id=%s AND o.status='delivered' AND o.placed_at>=NOW()-INTERVAL '30 days'
            GROUP BY oi.variant_id
        )
        SELECT p.name AS product_name,v.id AS variant_id,v.sku,v.title AS variant_name,
               GREATEST(v.stock_quantity-v.reserved_quantity,0) AS available_stock,
               ROUND(COALESCE(MAX(l.predicted_units) FILTER (WHERE l.horizon_days=7),COALESCE(s.units_30d,0)*7/30),2) AS forecast_7d,
               ROUND(COALESCE(MAX(l.predicted_units) FILTER (WHERE l.horizon_days=14),COALESCE(s.units_30d,0)*14/30),2) AS forecast_14d,
               ROUND(COALESCE(MAX(l.predicted_units) FILTER (WHERE l.horizon_days=30),COALESCE(s.units_30d,0)),2) AS forecast_30d,
               COALESCE(MAX(l.recommended_restock) FILTER (WHERE l.horizon_days=30),
                        GREATEST(CEIL(COALESCE(s.units_30d,0)*1.15)-GREATEST(v.stock_quantity-v.reserved_quantity,0),0)::INT) AS recommended_restock,
               COALESCE(MAX(l.days_until_stockout) FILTER (WHERE l.horizon_days=30),
                        CASE WHEN COALESCE(s.units_30d,0)>0 THEN GREATEST(v.stock_quantity-v.reserved_quantity,0)/(s.units_30d/30) END) AS days_until_stockout,
               MAX(l.model_name) AS model_name,MAX(l.model_version) AS model_version,MAX(l.forecast_date) AS forecast_date,
               CASE WHEN COUNT(l.variant_id)>0 THEN 'ml_model' ELSE 'sales_velocity_baseline' END AS source
        FROM product_variants v JOIN products p ON p.id=v.product_id
        LEFT JOIN latest l ON l.variant_id=v.id LEFT JOIN sales s ON s.variant_id=v.id
        WHERE p.store_id=%s AND v.is_active AND p.status<>'archived'
        GROUP BY p.id,v.id,s.units_30d
        ORDER BY recommended_restock DESC,days_until_stockout NULLS LAST,p.name
        LIMIT %s
        """,
        (store_id, store_id, store_id, limit),
    )
    return [dict(row) for row in cursor.fetchall()]
