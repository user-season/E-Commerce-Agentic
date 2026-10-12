from pathlib import Path
import importlib.util


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "payment_risk_model_service",
    ROOT / "model_service" / "app.py",
)
model_service = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(model_service)
explain_risk = model_service.explain_risk
score_payment_failure = model_service.score_payment_failure


def test_high_risk_features_have_stable_reason_codes():
    features = {
        "is_e_wallet": True,
        "is_night_time": True,
        "is_weekend": True,
        "total_amount": 8_000_000,
        "quantity": 5,
        "category": "electronics",
    }

    assert score_payment_failure(features) >= 0.5
    assert explain_risk(features) == [
        "e_wallet_payment",
        "night_time_transaction",
        "weekend_transaction",
        "high_order_value",
    ]


def test_low_risk_features_do_not_invent_reasons():
    features = {
        "payment_method": "bank_transfer",
        "total_amount": 250_000,
        "quantity": 1,
        "category": "home",
    }

    assert score_payment_failure(features) < 0.5
    assert explain_risk(features) == []
