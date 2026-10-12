from pathlib import Path
import importlib
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent_service"))


def test_agent_chat_falls_back_without_gemini_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    sys.modules.pop("services.gemini_service", None)

    gemini_service = importlib.import_module("services.gemini_service")

    answer = gemini_service.generate_agent_answer(
        question="Tong quan doanh thu?",
        lookback_days=7,
        data={
            "daily": [
                {"date": "2026-01-01", "revenue": 1000, "orders": 2},
            ],
            "by_region": [
                {"name": "Ho Chi Minh", "revenue": 1000, "orders": 2},
            ],
            "by_product": [
                {"name": "electronics", "revenue": 1000, "orders": 2},
            ],
            "analysis": {
                "totalRevenue": 1000,
                "totalOrders": 2,
                "totalProfit": 200,
                "aov": 500,
            },
        },
        history=[],
    )

    assert gemini_service.get_agent_backend_name() == "rule-based-fallback"
    assert "doanh thu" in answer.lower()
    assert "1.000" in answer


def test_customer_support_falls_back_to_scoped_order_context(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    sys.modules.pop("services.gemini_service", None)
    gemini_service = importlib.import_module("services.gemini_service")

    answer = gemini_service.generate_commerce_agent_answer(
        role="customer",
        question="Đơn gần nhất của tôi đang ở đâu?",
        context={
            "recent_orders": [
                {
                    "order_number": "ORD-2026-001",
                    "status": "shipping",
                    "payment_status": "paid",
                }
            ]
        },
    )

    assert "ORD-2026-001" in answer
    assert "shipping" in answer


def test_seller_copilot_falls_back_to_operational_summary(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    sys.modules.pop("services.gemini_service", None)
    gemini_service = importlib.import_module("services.gemini_service")

    answer = gemini_service.generate_commerce_agent_answer(
        role="seller",
        question="Tôi cần ưu tiên việc gì?",
        context={
            "metrics": {"pending_orders": 3},
            "low_stock": [{"sku": "SKU-1"}, {"sku": "SKU-2"}],
            "forecasts": [],
        },
    )

    assert "3" in answer
    assert "2" in answer
