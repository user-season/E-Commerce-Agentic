import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from .config import settings


logger = logging.getLogger(__name__)
_producer = None


def _get_producer():
    global _producer
    if not settings.kafka_bootstrap_servers:
        return None
    if _producer is None:
        try:
            from confluent_kafka import Producer

            _producer = Producer({"bootstrap.servers": settings.kafka_bootstrap_servers})
        except Exception:
            logger.exception("Kafka producer initialization failed")
            return None
    return _producer


def publish_order_events(order: dict, items: list[dict], user_reference: str) -> None:
    producer = _get_producer()
    if producer is None:
        return

    now = datetime.now(timezone.utc).isoformat()
    address = order.get("shipping_address") or {}
    for item in items:
        event = {
            "event_id": f"evt_order_{uuid4().hex[:16]}",
            "order_id": order["order_number"],
            "user_id": user_reference,
            "product_id": str(item["product_public_id"]),
            "category": item["category_slug"],
            "quantity": int(item["quantity"]),
            "unit_price": float(item["unit_price"]),
            "total_amount": float(item["line_total"]),
            "payment_method": order["payment_method"],
            "payment_status": "pending",
            "order_status": "created",
            "province": address.get("city", "unknown"),
            "event_time": now,
            "created_at": now,
        }
        try:
            producer.produce(settings.kafka_topic, json.dumps(event).encode("utf-8"))
            producer.poll(0)
        except Exception:
            logger.exception("Order event publication failed for %s", order["order_number"])

    producer.flush(2)
