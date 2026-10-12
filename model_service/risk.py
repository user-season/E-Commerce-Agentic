from typing import Any

def _bool_feature(features: dict[str, Any], name: str) -> bool:
    return bool(features.get(name, False))


def _risk_level(score: float) -> str:
    if score >= 0.75:
        return "high"
    if score >= 0.4:
        return "medium"
    return "low"


def score_payment_failure(features: dict[str, Any]) -> float:
    score = 0.05

    if _bool_feature(features, "is_e_wallet"):
        score += 0.16
    if _bool_feature(features, "is_cod"):
        score += 0.08
    if _bool_feature(features, "is_night_time"):
        score += 0.1
    if _bool_feature(features, "is_weekend"):
        score += 0.05

    total_amount = float(features.get("total_amount", 0))
    quantity = int(features.get("quantity", 0))
    category = features.get("category")

    if total_amount >= 10_000_000:
        score += 0.18
    elif total_amount >= 5_000_000:
        score += 0.1
    elif total_amount >= 2_000_000:
        score += 0.04

    if quantity >= 4:
        score += 0.04
    if category in {"electronics", "fashion"}:
        score += 0.06

    return round(min(max(score, 0.0), 0.99), 4)


def explain_risk(features: dict[str, Any]) -> list[str]:
    reasons = []
    if _bool_feature(features, "is_e_wallet"):
        reasons.append("e_wallet_payment")
    if _bool_feature(features, "is_night_time"):
        reasons.append("night_time_transaction")
    if _bool_feature(features, "is_weekend"):
        reasons.append("weekend_transaction")
    if float(features.get("total_amount", 0)) >= 5_000_000:
        reasons.append("high_order_value")
    if int(features.get("quantity", 0)) >= 4:
        reasons.append("large_quantity")
    if features.get("category") in {"electronics", "fashion"}:
        reasons.append("higher_risk_category")
    return reasons[:4]


