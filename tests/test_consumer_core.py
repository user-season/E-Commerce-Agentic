from datetime import datetime, timezone
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "consumer"))

from feature_engineering import build_transaction_features
from validator import validate_event


def make_event(**overrides):
    now = datetime.now(timezone.utc).isoformat()
    event = {
        "event_id": "evt_test",
        "order_id": "ord_test",
        "user_id": "user_test",
        "product_id": "prd_test",
        "category": "electronics",
        "quantity": 2,
        "unit_price": 100_000,
        "total_amount": 200_000,
        "payment_method": "e_wallet",
        "payment_status": "success",
        "order_status": "paid",
        "province": "Ho Chi Minh",
        "event_time": now,
        "created_at": now,
    }
    event.update(overrides)
    return event


def test_validate_event_accepts_valid_payload():
    is_valid, error_type, error_message = validate_event(make_event())

    assert is_valid is True
    assert error_type is None
    assert error_message is None


def test_validate_event_rejects_inconsistent_total_amount():
    is_valid, error_type, _ = validate_event(
        make_event(total_amount=999_999)
    )

    assert is_valid is False
    assert error_type == "inconsistent_total_amount"


def test_features_exclude_post_outcome_fields():
    features = build_transaction_features(make_event())

    assert "payment_status" not in features
    assert "order_status" not in features
    assert "is_failed_payment" not in features
    assert "is_pending_payment" not in features
    assert features["payment_method"] == "e_wallet"
    assert features["is_e_wallet"] is True
