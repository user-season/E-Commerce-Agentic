import os

import mlflow
import mlflow.sklearn
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from mlflow.models import infer_signature
from mlops.common import get_connection, start_tracking, source_revision, dataset_digest
from shared.demand import build_training_frame, build_forecast_rows, train_candidate


MODEL_NAME = os.getenv("FORECAST_MODEL_NAME", "sku_demand_forecaster")
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000")
LOOKBACK_DAYS = int(os.getenv("FORECAST_LOOKBACK_DAYS", "180"))
MIN_TRAINING_ROWS = int(os.getenv("FORECAST_MIN_TRAINING_ROWS", "90"))
HORIZONS = (7, 14, 30)
FEATURES = ["day_of_week", "month", "lag_1", "lag_7", "rolling_7", "rolling_28"]


def load_source_data(conn) -> tuple[pd.DataFrame, pd.DataFrame]:
    sales = pd.read_sql_query(
        """
        SELECT oi.variant_id, DATE(o.placed_at) AS sale_date, SUM(oi.quantity)::FLOAT AS units
        FROM order_items oi
        JOIN orders o ON o.id=oi.order_id
        WHERE o.status='delivered' AND o.placed_at >= CURRENT_DATE-(%s * INTERVAL '1 day') AND o.placed_at < CURRENT_DATE
        GROUP BY oi.variant_id, DATE(o.placed_at)
        ORDER BY sale_date
        """,
        conn,
        params=(LOOKBACK_DAYS,),
    )
    inventory = pd.read_sql_query(
        """
        SELECT v.id AS variant_id,p.id AS product_id,p.store_id,v.sku,
               GREATEST(v.stock_quantity-v.reserved_quantity,0)::INT AS available_stock
        FROM product_variants v JOIN products p ON p.id=v.product_id
        WHERE v.is_active AND p.status<>'archived'
        """,
        conn,
    )
    if not sales.empty:
        sales["sale_date"] = pd.to_datetime(sales["sale_date"])
    return sales, inventory








def persist_forecasts(conn, rows) -> None:
    if not rows:
        return
    with conn.cursor() as cursor:
        execute_values(
            cursor,
            """
            INSERT INTO demand_forecasts(
                store_id,product_id,variant_id,forecast_date,horizon_days,predicted_units,
                lower_bound,upper_bound,recommended_restock,days_until_stockout,model_name,model_version
            ) VALUES %s
            ON CONFLICT(variant_id,forecast_date,horizon_days,model_version) DO UPDATE SET
                predicted_units=EXCLUDED.predicted_units,lower_bound=EXCLUDED.lower_bound,
                upper_bound=EXCLUDED.upper_bound,recommended_restock=EXCLUDED.recommended_restock,
                days_until_stockout=EXCLUDED.days_until_stockout,created_at=NOW()
            """,
            rows,
        )
    conn.commit()




def main():
    revision = source_revision()
    client = start_tracking(os.getenv("FORECAST_EXPERIMENT_NAME", "ecommerce-demand-forecast-v2"))
    with mlflow.start_run() as run:
        with get_connection() as conn:
            sales, inventory = load_source_data(conn)
        if inventory.empty:
            raise ValueError("No active product variants")
        frame, _ = build_training_frame(sales, inventory)
        model, metrics = train_candidate(frame)
        passed = metrics["mae"] <= metrics["baseline_mae"] and metrics["wape"] <= float(os.getenv("FORECAST_MAX_WAPE", "1.0"))
        mlflow.log_params({"model_name": MODEL_NAME, "lookback_days": LOOKBACK_DAYS, "rows": len(frame),
                           "evaluation": "recursive_30_day_holdout", "dataset_sha256": dataset_digest(frame)})
        mlflow.log_metrics({**metrics, "quality_gate_passed": float(passed)})
        mlflow.set_tags({"quality_gate": "passed" if passed else "failed", "source_revision": revision})
        info = mlflow.sklearn.log_model(
            model, name="model", input_example=frame[FEATURES].head(3),
            signature=infer_signature(frame[FEATURES], model.predict(frame[FEATURES])),
            pip_requirements=["scikit-learn==1.8.0", "pandas==2.3.3", "numpy==2.2.6", "scipy==1.17.0", "joblib==1.5.3"],
        )
        mlflow.log_dict({"model_name": MODEL_NAME, "mlflow_run_id": run.info.run_id,
                         "source_revision": revision, "quality_gate_passed": passed, "metrics": metrics,
                         "feature_schema_version": "demand-v2-utc", "features": FEATURES}, "forecast_metadata.json")
        if not passed:
            raise RuntimeError(f"Forecast failed quality gate: {metrics}")
        version = mlflow.register_model(info.model_uri, MODEL_NAME, await_registration_for=120)
        client.set_model_version_tag(MODEL_NAME, version.version, "quality_gate", "passed")
        print(f"Registered {MODEL_NAME}/{version.version}; run batch forecast explicitly")


if __name__ == "__main__":
    main()


