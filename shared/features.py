from datetime import datetime, timezone

FEATURE_SCHEMA_VERSION = "payment-risk-v2-utc-monday0"
NUMERIC_FEATURES = ["quantity", "unit_price", "total_amount", "event_hour", "event_weekday"]
CATEGORICAL_FEATURES = ["category", "payment_method", "province"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def utc_datetime(value: str | datetime) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value
    # Legacy TIMESTAMP columns contain UTC wall time. See migration runbook.
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def build_transaction_features(event: dict) -> dict:
    event_time = utc_datetime(event["event_time"])
    quantity = int(event["quantity"])
    total_amount = float(event["total_amount"])
    return {
        "quantity": quantity,
        "unit_price": float(event["unit_price"]),
        "total_amount": total_amount,
        "amount_per_item": total_amount / max(quantity, 1),
        "payment_method": event["payment_method"],
        "category": event["category"],
        "province": event["province"],
        "event_hour": event_time.hour,
        "event_weekday": event_time.weekday(),
        "is_weekend": event_time.weekday() >= 5,
        "is_night_time": event_time.hour < 6 or event_time.hour >= 22,
        "is_e_wallet": event["payment_method"] == "e_wallet",
        "is_cod": event["payment_method"] == "cod",
    }
