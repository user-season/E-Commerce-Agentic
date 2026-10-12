import json
import os
import time
import psycopg2

from confluent_kafka import Consumer, KafkaException
from prometheus_client import Counter, Histogram, start_http_server
import requests

from db import (
    get_connection, insert_raw_event, insert_clean_event,
    insert_invalid_event, insert_prediction
)
from feature_engineering import build_transaction_features
from validator import validate_event

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "transaction_events")
KAFKA_GROUP_ID = os.getenv("KAFKA_GROUP_ID", "transaction-consumer-group")
MODEL_SERVICE_URL = os.getenv("MODEL_SERVICE_URL", "http://model-service:8000/predict")
MODEL_TIMEOUT_SECONDS = float(os.getenv("MODEL_TIMEOUT_SECONDS", "5"))

# Metrics
TRANSACTION_PROCESSED_TOTAL = Counter("transaction_processed_total", "Total processed")
TRANSACTION_VALID_TOTAL = Counter("transaction_valid_total", "Total valid")
TRANSACTION_INVALID_TOTAL = Counter("transaction_invalid_total", "Total invalid")
TRANSACTION_DUPLICATE_TOTAL = Counter("transaction_duplicate_total", "Total duplicate events")
PAYMENT_FAILED_TOTAL = Counter("payment_failed_total", "Total failed payments")
TRANSACTION_REVENUE_VND_TOTAL = Counter(
    "transaction_revenue_vnd_total",
    "Total successful transaction revenue in VND"
)
TRANSACTION_EVENTS_TOTAL = Counter(
    "transaction_events_total",
    "Total transaction events by final processing status",
    ["status"]
)
PROCESSING_LATENCY = Histogram("transaction_processing_latency_seconds", "Processing latency")
PREDICTION_TOTAL = Counter("transaction_prediction_total", "Total predictions logged")
PREDICTION_ERROR_TOTAL = Counter("transaction_prediction_error_total", "Total prediction errors")
HIGH_RISK_PREDICTION_TOTAL = Counter("transaction_high_risk_prediction_total", "Total high-risk")
MODEL_LATENCY = Histogram("transaction_model_latency_seconds", "Model service request latency")
MODEL_REQUEST_ERROR_TOTAL = Counter(
    "model_request_error_total",
    "Total model service request errors"
)
CONSUMER_BATCH_COMMIT_TOTAL = Counter(
    "consumer_batch_commit_total",
    "Total successful consumer batch commits"
)
CONSUMER_BATCH_COMMIT_ERROR_TOTAL = Counter(
    "consumer_batch_commit_error_total",
    "Total failed consumer batch commits"
)
DATABASE_RECONNECT_TOTAL = Counter(
    "database_reconnect_total",
    "Total database reconnect attempts"
)


def create_kafka_consumer() -> Consumer:
    return Consumer({
        "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
        "group.id": KAFKA_GROUP_ID,
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False
    })

# --- connect to DB ---
def get_db_connection_with_retry(max_retries=5, delay=2):
    for i in range(max_retries):
        try:
            conn = get_connection()
            conn.autocommit = False
            return conn
        except psycopg2.OperationalError as e:
            print(f"Database connection failed. Retrying in {delay}s... ({i+1}/{max_retries})")
            time.sleep(delay)
    raise Exception("Could not connect to database after retries.")

def predict_transaction(event: dict) -> dict:
    features = build_transaction_features(event)
    started_at = time.time()
    try:
        response = requests.post(
            MODEL_SERVICE_URL,
            json={"event_id": event["event_id"], "features": features},
            timeout=MODEL_TIMEOUT_SECONDS
        )
        response.raise_for_status()
        return response.json()
    finally:
        MODEL_LATENCY.observe(time.time() - started_at)

def process_event(conn, event: dict):
    start_time = time.time()
    try:
        insert_raw_event(conn, event)
        is_valid, error_type, error_message = validate_event(event)

        if not is_valid:
            insert_invalid_event(conn, event, error_type, error_message)
            TRANSACTION_INVALID_TOTAL.inc()
            TRANSACTION_EVENTS_TOTAL.labels(status="invalid").inc()
            return

        # --- nếu dữ liệu bị duplicate ---
        is_inserted = insert_clean_event(conn, event)
        if not is_inserted:
            print(f"Duplicate event_id ignored: {event.get('event_id')}")
            insert_invalid_event(
                conn,
                event,
                "duplicate_event",
                "event_id already exists in clean_transaction_events",
            )
            TRANSACTION_DUPLICATE_TOTAL.inc()
            TRANSACTION_INVALID_TOTAL.inc()
            TRANSACTION_EVENTS_TOTAL.labels(status="duplicate").inc()
            return

        TRANSACTION_VALID_TOTAL.inc()
        payment_status = event.get("payment_status", "unknown")
        TRANSACTION_EVENTS_TOTAL.labels(status=payment_status).inc()

        if payment_status == "success":
            TRANSACTION_REVENUE_VND_TOTAL.inc(float(event.get("total_amount", 0)))

        if payment_status == "failed":
            PAYMENT_FAILED_TOTAL.inc()

        try:
            prediction = predict_transaction(event)
            insert_prediction(conn, event["event_id"], prediction)
            PREDICTION_TOTAL.inc()

            if prediction.get("risk_level") == "high":
                HIGH_RISK_PREDICTION_TOTAL.inc()
        except Exception as exc:
            PREDICTION_ERROR_TOTAL.inc()
            MODEL_REQUEST_ERROR_TOTAL.inc()
            print(f"Prediction failed for event_id={event.get('event_id')}: {exc}")

    finally:
        latency = time.time() - start_time
        PROCESSING_LATENCY.observe(latency)
        TRANSACTION_PROCESSED_TOTAL.inc()

def main():
    print("Consumer started...")
    start_http_server(8001)
    
    conn = get_db_connection_with_retry()
    consumer = create_kafka_consumer()
    consumer.subscribe([KAFKA_TOPIC])

    # --- Batching ---
    BATCH_SIZE = 100
    batch_count = 0
    last_commit_time = time.time()

    try:
        while True:
            msg = consumer.poll(1.0)
            
            if msg is not None:
                if msg.error():
                    print(f"Kafka error: {msg.error()}")
                    continue
                    
                try:
                    event = json.loads(msg.value().decode("utf-8"))
                    
                    # Xử lý tự động kết nối lại DB nếu InterfaceError
                    try:
                        process_event(conn, event)
                    except (psycopg2.InterfaceError, psycopg2.OperationalError):
                        print("DB connection lost. Reconnecting...")
                        DATABASE_RECONNECT_TOTAL.inc()
                        conn = get_db_connection_with_retry()
                        process_event(conn, event) # Thử lại
                        
                    batch_count += 1
                except Exception as exc:
                    print(f"Error processing message: {exc}")
                    conn.rollback() # Tránh treo transaction nếu lỗi bất ngờ
            
            # --- Batching ---
            now = time.time()
            if batch_count >= BATCH_SIZE or (batch_count > 0 and now - last_commit_time >= 2.0):
                try:
                    conn.commit()
                    consumer.commit()
                    CONSUMER_BATCH_COMMIT_TOTAL.inc()
                    print(f"--- Committed batch of {batch_count} events ---")
                    batch_count = 0
                    last_commit_time = now
                except Exception as e:
                    print(f"Error during commit: {e}")
                    CONSUMER_BATCH_COMMIT_ERROR_TOTAL.inc()
                    conn.rollback()
                    DATABASE_RECONNECT_TOTAL.inc()
                    conn = get_db_connection_with_retry()

    except KeyboardInterrupt:
        print("Consumer stopped manually")
    finally:
        consumer.close()
        if conn:
            conn.close()

if __name__ == "__main__":
    main()
