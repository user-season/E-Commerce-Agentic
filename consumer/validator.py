from datetime import datetime, timedelta, timezone

REQUIRED_FIELDS = [
    "event_id", "order_id", "user_id", "product_id", "category",
    "quantity", "unit_price", "total_amount", "payment_method",
    "payment_status", "order_status", "province", "event_time", "created_at"
]

VALID_PAYMENT_STATUS = {"success", "failed", "pending"}
VALID_ORDER_STATUS = {"created", "paid", "payment_failed", "cancelled", "refunded"}

def validate_event(event: dict) -> tuple[bool, str | None, str | None]:
    for field in REQUIRED_FIELDS:
        if field not in event:
            return False, "missing_field", f"Missing required field: {field}"

    if not event.get("event_id"):
        return False, "missing_event_id", "event_id is required"
    if not event.get("user_id"):
        return False, "missing_user_id", "user_id is required"
    if not event.get("order_id"):
        return False, "missing_order_id", "order_id is required"

    try:
        quantity = int(event["quantity"])
        if quantity <= 0:
            return False, "invalid_quantity", "quantity must be greater than 0"
    except Exception:
        return False, "invalid_quantity", "quantity must be an integer"

    try:
        unit_price = float(event["unit_price"])
        if unit_price <= 0:
            return False, "invalid_unit_price", "unit_price must be greater than 0"
    except Exception:
        return False, "invalid_unit_price", "unit_price must be numeric"

    try:
        total_amount = float(event["total_amount"])
        if total_amount <= 0:
            return False, "invalid_total_amount", "total_amount must be greater than 0"
    except Exception:
        return False, "invalid_total_amount", "total_amount must be numeric"

    expected_total = int(event["quantity"]) * float(event["unit_price"])
    actual_total = float(event["total_amount"])

    if abs(expected_total - actual_total) > 0.01:
        return False, "inconsistent_total_amount", "total_amount must equal quantity * unit_price"

    if event["payment_status"] not in VALID_PAYMENT_STATUS:
        return False, "invalid_payment_status", f"Invalid payment_status: {event['payment_status']}"

    if event["order_status"] not in VALID_ORDER_STATUS:
        return False, "invalid_order_status", f"Invalid order_status: {event['order_status']}"

    # --- ĐÃ SỬA LỖI TIMEZONE Ở ĐÂY ---
    try:
        # Xử lý chuỗi ISO có chứa "Z" (chuẩn UTC)
        time_str = event["event_time"].replace("Z", "+00:00")
        event_time = datetime.fromisoformat(time_str)
        
        # Nếu datetime không có timezone, gắn nó với UTC
        if event_time.tzinfo is None:
            event_time = event_time.replace(tzinfo=timezone.utc)
    except Exception:
        return False, "invalid_event_time", "event_time must be ISO datetime"

    # Dùng timezone.utc cho thời gian hiện tại
    now = datetime.now(timezone.utc)

    if event_time < now - timedelta(hours=2):
        return False, "late_event", "event_time is too old"

    return True, None, None