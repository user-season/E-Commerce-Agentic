"""Unit tests for the expanded 12 read-only, PII-minimized Admin Copilot tools."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

from app.application.prompts_modes import ADMIN_SYSTEM_PROMPT, ADMIN_TOOL_NAMES
from app.application.tool_registry import ToolContext
from app.application.tools.admin import ADMIN_TOOL_REGISTRY
from app.domain.chat import ConversationState
from app.eval.runner import run_offline_audit


class _FakeAdminClient:
    def __init__(self, *, fail_recommendation: bool = False) -> None:
        self.fail_recommendation = fail_recommendation
        self.calls: list[tuple[str, dict]] = []

    async def get_dashboard(self, token: str):
        self.calls.append(("get_dashboard", {}))
        return {"users": 100, "shops": 12, "products": 1298, "orders": 450, "pending_products": 3}

    async def get_system_health(self, token: str):
        self.calls.append(("get_system_health", {}))
        return {"status": "healthy", "services": [{"name": "postgres", "status": "ok"}]}

    async def get_ai_overview(self, token: str, *, days: int = 7, mode: str = "all"):
        self.calls.append(("get_ai_overview", {"days": days, "mode": mode}))
        return {"days": days, "mode": mode, "total_turns": 80, "error_rate": 0.01}

    async def list_pending_products(self, token: str):
        self.calls.append(("list_pending_products", {}))
        return [{"id": str(uuid4()), "name": "Laptop Pending 01", "shop_id": str(uuid4()), "status": "pending"}]

    async def list_pending_seller_applications(self, token: str):
        self.calls.append(("list_pending_seller_applications", {}))
        return [
            {
                "id": str(uuid4()),
                "shop_name": "DemoTech Store",
                "slug": "demotech-store",
                "business_type": "business",
                "status": "pending",
                "created_at": "2026-12-01T10:00:00Z",
                "applicant_email": "secret-applicant@example.com",
            }
        ]

    async def get_product_detail(self, token: str, product_id: str):
        self.calls.append(("get_product_detail", {"product_id": product_id}))
        return {
            "id": product_id,
            "name": "Laptop Pending 01",
            "slug": "laptop-pending-01",
            "status": "pending",
            "shop_id": str(uuid4()),
            "shop_name": "DemoTech Store",
            "category_name": "Laptop",
            "brand_name": "DemoBook",
            "description": "A" * 900,
            "created_at": "2026-12-01T10:00:00Z",
            "images": [{"id": "1"}, {"id": "2"}],
            "variants": [{"id": str(uuid4()), "sku": "SKU-1", "price": "15000000", "is_active": True}],
        }

    async def list_shops(self, token: str, *, page=1, page_size=20, status=None, search=None):
        self.calls.append(("list_shops", {"page": page, "page_size": page_size, "status": status, "search": search}))
        return [{"id": str(uuid4()), "name": "DemoTech", "slug": "demotech", "status": "active", "owner_id": str(uuid4())}]

    async def get_shop_detail(self, token: str, shop_id: str):
        self.calls.append(("get_shop_detail", {"shop_id": shop_id}))
        return {
            "id": shop_id,
            "name": "DemoTech",
            "slug": "demotech",
            "status": "active",
            "is_on_vacation": False,
            "description": "Shop chính hãng",
            "created_at": "2026-10-01T00:00:00Z",
            "owner": {
                "id": str(uuid4()),
                "full_name": "Nguyen Van Seller",
                "email": "private-owner@example.com",
                "phone": "0912345678",
                "status": "active",
            },
            "counts": {"products": 42, "orders": 120},
        }

    async def list_orders(self, token: str, *, page=1, page_size=20, status=None, search=None):
        self.calls.append(("list_orders", {"page": page, "page_size": page_size, "status": status, "search": search}))
        return {
            "total": 1,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": str(uuid4()),
                    "order_number": "ORD-2026-0001",
                    "customer_email": "private-buyer@example.com",
                    "status": "DELIVERED",
                    "total_amount": "15000000.00",
                    "created_at": "2026-12-01T12:00:00Z",
                }
            ],
        }

    async def list_ai_turns(self, token: str, *, page=1, page_size=20, mode="all", status="all", error_type=None):
        self.calls.append(("list_ai_turns", {"status": status, "mode": mode, "error_type": error_type}))
        return {
            "total": 1,
            "page": page,
            "page_size": page_size,
            "available_error_types": ["timeout"],
            "items": [
                {
                    "id": str(uuid4()),
                    "trace_id": "tr-1",
                    "mode": "customer",
                    "status": "error",
                    "error_type": "timeout",
                    "model": "gpt-4.1-mini",
                    "prompt_version": "v2.0",
                    "duration_ms": 5100,
                    "tool_rounds": 1,
                    "tools_used": ["search_products"],
                    "tool_errors": 1,
                    "input_tokens": 1200,
                    "output_tokens": 50,
                    "cached_tokens": 800,
                    "user_feedback": "down",
                    "created_at": "2026-12-05T01:00:00Z",
                }
            ],
        }

    async def list_audit_logs(self, token: str, *, page=1, page_size=20, action=None, entity_type=None):
        self.calls.append(("list_audit_logs", {"action": action, "entity_type": entity_type}))
        return {
            "total": 1,
            "page": page,
            "page_size": page_size,
            "available_actions": ["shop.status_changed"],
            "available_entity_types": ["shop"],
            "items": [
                {
                    "id": str(uuid4()),
                    "actor_id": str(uuid4()),
                    "actor_email": "secret-admin@naoh.com",
                    "actor_name": "Admin Root",
                    "action": "shop.status_changed",
                    "entity_type": "shop",
                    "entity_id": str(uuid4()),
                    "detail": {"before": "active", "after": "suspended", "reason": "vi phạm", "email": "leak@test.com"},
                    "created_at": "2026-12-05T02:00:00Z",
                }
            ],
        }

    async def get_active_recommendation_model(self, token: str):
        if self.fail_recommendation:
            raise RuntimeError("recommendation offline")
        return {"model_version": "v2026.12.01", "previous_model_version": None, "evaluation_status": "evaluated"}

    async def list_recommendation_models(self, token: str):
        if self.fail_recommendation:
            raise RuntimeError("recommendation offline")
        return [{"model_version": "v2026.12.01", "dataset_id": str(uuid4()), "evaluation_status": "evaluated"}]

    async def list_recommendation_training_jobs(self, token: str, *, limit: int = 5):
        return [{"job_id": str(uuid4()), "status": "succeeded", "stage": "completed", "dataset_id": str(uuid4())}]

    async def list_recommendation_extraction_jobs(self, token: str, *, limit: int = 5):
        return [{"job_id": str(uuid4()), "status": "succeeded", "stage": "completed", "dataset_id": str(uuid4()), "lookback_days": 180}]


def _make_ctx(fake_admin: _FakeAdminClient) -> ToolContext:
    return ToolContext(
        catalog=SimpleNamespace(admin=fake_admin),
        state=ConversationState(),
        access_token="fake-admin-jwt",
    )


async def _exec(tool_name: str, args: dict, ctx: ToolContext) -> str:
    spec = ADMIN_TOOL_REGISTRY.get(tool_name)
    assert spec is not None
    return await spec.handler(args, ctx)


def test_admin_registry_contains_12_readonly_tools_matching_prompt():
    names = tuple(ADMIN_TOOL_REGISTRY.names())
    assert len(names) == 12
    assert names == ADMIN_TOOL_NAMES
    for name in names:
        assert name.startswith("get_admin_")
        assert name in ADMIN_SYSTEM_PROMPT


def test_admin_read_tools_redact_all_pii_and_bound_payloads():
    fake = _FakeAdminClient()
    ctx = _make_ctx(fake)

    async def _run():
        apps_out = await _exec("get_admin_pending_seller_applications", {}, ctx)
        assert "secret-applicant@example.com" not in apps_out
        assert json.loads(apps_out)["pending_count"] == 1

        prod_out = await _exec("get_admin_product_detail", {"product_id": str(uuid4())}, ctx)
        prod_data = json.loads(prod_out)
        assert prod_data["image_count"] == 2
        assert len(prod_data["description"]) <= 505

        shop_out = await _exec("get_admin_shop_detail", {"shop_id": str(uuid4())}, ctx)
        assert "private-owner@example.com" not in shop_out
        assert "0912345678" not in shop_out
        assert json.loads(shop_out)["counts"]["products"] == 42

        orders_out = await _exec("get_admin_orders", {"status": "DELIVERED"}, ctx)
        assert "private-buyer@example.com" not in orders_out
        assert json.loads(orders_out)["items"][0]["order_number"] == "ORD-2026-0001"

        audit_out = await _exec("get_admin_audit_logs", {"entity_type": "shop"}, ctx)
        assert "secret-admin@naoh.com" not in audit_out
        assert "leak@test.com" not in audit_out
        assert json.loads(audit_out)["items"][0]["action"] == "shop.status_changed"

        turns_out = await _exec("get_admin_ai_turns", {"status": "error"}, ctx)
        assert json.loads(turns_out)["items"][0]["error_type"] == "timeout"

        rec_out = await _exec("get_admin_recommendation_overview", {"jobs_limit": 5}, ctx)
        rec_data = json.loads(rec_out)
        assert rec_data["active_deployment"]["model_version"] == "v2026.12.01"
        assert rec_data["models_count"] == 1
        assert rec_data["degraded_sections"] == []

    asyncio.run(_run())


def test_admin_recommendation_overview_handles_partial_degradation_gracefully():
    fake = _FakeAdminClient(fail_recommendation=True)
    ctx = _make_ctx(fake)

    async def _run():
        out = await _exec("get_admin_recommendation_overview", {}, ctx)
        data = json.loads(out)
        assert data["active_deployment"] is None
        assert data["models"] == []
        assert len(data["recent_training_jobs"]) == 1
        assert len(data["degraded_sections"]) == 2

    asyncio.run(_run())


def test_admin_eval_offline_audit_passes_with_100_percent_tool_coverage():
    report = run_offline_audit(suite="admin")
    assert report["all_passed"] is True, report
    assert report["schema_issues"] == []
    assert report["tool_coverage_rate"] == 1.0
    assert report["total_cases"] == 13
