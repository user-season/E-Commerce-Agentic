import json
import os
import psycopg2
from psycopg2.extras import Json
from shared.features import utc_datetime

def get_connection():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "ecommerce_streaming"),
        user=os.getenv("POSTGRES_USER", "app"),
        password=os.getenv("POSTGRES_PASSWORD", "app"),
    )

def insert_raw_event(conn, event: dict):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO raw_transaction_events(event_id, raw_payload)
            VALUES (%s, %s)
            """,
            (event.get("event_id"), Json(event))
        )

def insert_invalid_event(conn, event: dict, error_type: str, error_message: str):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO invalid_transaction_events(
                event_id, error_type, error_message, raw_payload
            )
            VALUES (%s, %s, %s, %s)
            """,
            (event.get("event_id"), error_type, error_message, Json(event))
        )

# --- ĐÃ SỬA: Trả về trạng thái thay vì raise Exception ---
def insert_clean_event(conn, event: dict) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO clean_transaction_events(
                event_id, order_id, user_id, product_id, category,
                quantity, unit_price, total_amount, payment_method,
                payment_status, order_status, province, event_time, created_at
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (event_id) DO NOTHING
            RETURNING event_id
            """,
            (
                event["event_id"], event["order_id"], event["user_id"],
                event["product_id"], event["category"], int(event["quantity"]),
                float(event["unit_price"]), float(event["total_amount"]),
                event["payment_method"], event["payment_status"],
                event["order_status"], event["province"],
                utc_datetime(event["event_time"]).replace(tzinfo=None),
                utc_datetime(event["created_at"]).replace(tzinfo=None)
            )
        )
        return cur.fetchone() is not None

def insert_prediction(conn, event_id: str, prediction: dict):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO transaction_predictions(
                event_id, model_name, model_version,
                prediction, risk_score, risk_level, reason_codes,
                mlflow_run_id, registered_model_version, bento_tag, release_id
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                event_id, prediction.get("model_name"), prediction.get("model_version"),
                prediction.get("prediction"), prediction.get("risk_score"), prediction.get("risk_level"),
                Json(prediction.get("reason_codes", [])),
                prediction.get("mlflow_run_id"), prediction.get("registered_model_version"),
                prediction.get("bento_tag"), prediction.get("release_id"),
            )
        )
