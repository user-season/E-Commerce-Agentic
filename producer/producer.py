import json
import os
import random
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from confluent_kafka import Producer


KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "transaction_events")
INTERVAL_SECONDS = float(os.getenv("PRODUCER_INTERVAL_SECONDS", "5"))
CONTROL_PORT = int(os.getenv("PRODUCER_CONTROL_PORT", "8020"))
VALID_SIM_MODES = {
    "normal",
    "payment_failure",
    "invalid_data",
    "late_event",
    "duplicate_event",
}
_scenario_lock = threading.Lock()
_sim_mode = os.getenv("SIM_MODE", "normal")
if _sim_mode not in VALID_SIM_MODES:
    _sim_mode = "normal"
_last_event_for_duplicate = None

producer = Producer({
    "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS
})

CATEGORIES = ["electronics", "fashion", "beauty", "books", "home", "sports", "food"]
PAYMENT_METHODS = ["credit_card", "e_wallet", "bank_transfer", "cod"]
PROVINCES = ["Ho Chi Minh", "Ha Noi", "Da Nang", "Can Tho", "Binh Duong", "Dong Nai"]


def get_sim_mode() -> str:
    with _scenario_lock:
        return _sim_mode


def set_sim_mode(mode: str) -> str:
    global _sim_mode

    if mode not in VALID_SIM_MODES:
        raise ValueError(f"Unsupported mode: {mode}")

    with _scenario_lock:
        _sim_mode = mode

    return _sim_mode


def delivery_report(err, msg):
    if err is not None:
        print(f"Delivery failed: {err}")
    else:
        print(f"Sent event to topic={msg.topic()} partition={msg.partition()} offset={msg.offset()}")

def create_transaction_event() -> dict:
    global _last_event_for_duplicate

    if get_sim_mode() == "duplicate_event" and _last_event_for_duplicate and random.random() < 0.65:
        duplicate = dict(_last_event_for_duplicate)
        duplicate["created_at"] = datetime.now(timezone.utc).isoformat()
        return duplicate

    event_id = f"evt_{uuid.uuid4().hex[:12]}"
    order_id = f"ord_{uuid.uuid4().hex[:12]}"
    user_id = f"user_{random.randint(1, 5000)}"
    product_id = f"prd_{random.randint(1, 1000)}"

    category = random.choice(CATEGORIES)
    quantity = random.randint(1, 5)
    unit_price = random.randint(50_000, 5_000_000)
    total_amount = quantity * unit_price

    payment_method = random.choice(PAYMENT_METHODS)
    payment_status = random.choices(
        ["success", "failed", "pending"],
        weights=[0.85, 0.1, 0.05],
        k=1
    )[0]

    if payment_status == "success":
        order_status = "paid"
    elif payment_status == "failed":
        order_status = "payment_failed"
    else:
        order_status = "created"

    # Sử dụng chuẩn UTC với timezone rõ ràng
    now = datetime.now(timezone.utc)

    event = {
        "event_id": event_id,
        "order_id": order_id,
        "user_id": user_id,
        "product_id": product_id,
        "category": category,
        "quantity": quantity,
        "unit_price": unit_price,
        "total_amount": total_amount,
        "payment_method": payment_method,
        "payment_status": payment_status,
        "order_status": order_status,
        "province": random.choice(PROVINCES),
        "event_time": now.isoformat(),
        "created_at": now.isoformat()
    }

    event = apply_simulation_mode(event)

    if get_sim_mode() in {"normal", "payment_failure", "duplicate_event"}:
        _last_event_for_duplicate = dict(event)

    return event

def apply_simulation_mode(event: dict) -> dict:
    sim_mode = get_sim_mode()

    if sim_mode == "payment_failure":
        if random.random() < 0.7:
            event["payment_status"] = "failed"
            event["order_status"] = "payment_failed"
            event["payment_method"] = "e_wallet"

    elif sim_mode == "invalid_data":
        error_type = random.choice([
            "missing_user_id",
            "negative_amount",
            "invalid_payment_status",
            "zero_quantity"
        ])

        if error_type == "missing_user_id":
            event["user_id"] = None
        elif error_type == "negative_amount":
            event["total_amount"] = -100000
        elif error_type == "invalid_payment_status":
            event["payment_status"] = "unknown_status"
        elif error_type == "zero_quantity":
            event["quantity"] = 0

    elif sim_mode == "late_event":
        old_time = datetime.now(timezone.utc) - timedelta(hours=3)
        event["event_time"] = old_time.isoformat()

    return event


class ProducerControlHandler(BaseHTTPRequestHandler):
    def _send_json(self, status_code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in {"/health", "/scenario"}:
            self._send_json(
                200,
                {
                    "status": "ok",
                    "mode": get_sim_mode(),
                    "valid_modes": sorted(VALID_SIM_MODES),
                },
            )
            return

        self._send_json(404, {"status": "not_found"})

    def do_POST(self):
        if self.path != "/scenario":
            self._send_json(404, {"status": "not_found"})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(content_length).decode("utf-8")
            payload = json.loads(body) if body else {}
            mode = str(payload.get("mode", "normal"))
            current_mode = set_sim_mode(mode)
            print(f"Simulation mode changed to: {current_mode}")
            self._send_json(200, {"status": "ok", "mode": current_mode})
        except ValueError as exc:
            self._send_json(
                400,
                {
                    "status": "error",
                    "message": str(exc),
                    "valid_modes": sorted(VALID_SIM_MODES),
                },
            )
        except Exception as exc:
            self._send_json(500, {"status": "error", "message": str(exc)})

    def log_message(self, format, *args):
        return


def start_control_server():
    server = ThreadingHTTPServer(("0.0.0.0", CONTROL_PORT), ProducerControlHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"Producer control API started on port {CONTROL_PORT}")


def main():
    print("Producer started")
    print(f"Kafka bootstrap servers: {KAFKA_BOOTSTRAP_SERVERS}")
    print(f"Topic: {KAFKA_TOPIC}")
    print(f"Simulation mode: {get_sim_mode()}")
    start_control_server()

    try:
        while True:
            event = create_transaction_event()
            event_value = json.dumps(event).encode("utf-8")

            producer.produce(
                topic=KAFKA_TOPIC,
                value=event_value,
                callback=delivery_report
            )

            producer.poll(0)
            time.sleep(INTERVAL_SECONDS)
    except KeyboardInterrupt:
        print("\nStopping producer...")
    finally:
        # Xả (flush) các tin nhắn còn sót lại trước khi tắt
        producer.flush()
        print("Producer stopped gracefully.")

if __name__ == "__main__":
    main()
