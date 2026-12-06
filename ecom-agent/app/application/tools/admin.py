"""Read-only, PII-minimized operational tools for the Admin Operations Copilot mode."""

from __future__ import annotations

import asyncio
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.application.tool_registry import ToolContext, ToolRegistry, ToolSpec, serialize_tool_output
from app.infrastructure.backend.errors import CatalogRequestError
from app.infrastructure.backend.sanitizer import truncate_text

_PII_DETAIL_KEYS = frozenset({
    "email",
    "actor_email",
    "customer_email",
    "phone",
    "recipient_phone",
    "address_line",
})


class _AiAnalyticsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    days: Literal[1, 7, 30, 90] = 7
    mode: Literal["all", "customer", "seller", "admin"] = "all"


class _ProductIdArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: UUID


class _ShopIdArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shop_id: UUID


class _AdminShopsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: int = Field(default=1, ge=1, le=50)
    page_size: int = Field(default=20, ge=1, le=30)
    status: Literal["all", "active", "suspended"] = "all"
    search: str | None = Field(default=None, max_length=120)


class _AdminOrdersArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: int = Field(default=1, ge=1, le=50)
    page_size: int = Field(default=20, ge=1, le=30)
    status: Literal[
        "all",
        "PENDING",
        "CONFIRMED",
        "PROCESSING",
        "SHIPPED",
        "DELIVERED",
        "CANCELLED",
        "PARTIALLY_CANCELLED",
    ] = "all"
    search: str | None = Field(default=None, max_length=80)


class _AdminAiTurnsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: int = Field(default=1, ge=1, le=50)
    page_size: int = Field(default=15, ge=1, le=30)
    mode: Literal["all", "customer", "seller", "admin"] = "all"
    status: Literal["all", "ok", "error"] = "all"
    error_type: str | None = Field(default=None, max_length=80)


class _AdminAuditLogsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: int = Field(default=1, ge=1, le=50)
    page_size: int = Field(default=15, ge=1, le=30)
    action: str | None = Field(default=None, max_length=80)
    entity_type: str | None = Field(default=None, max_length=60)


class _RecommendationOverviewArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    jobs_limit: int = Field(default=5, ge=1, le=15)


def _strip_pii_dict(obj: Any) -> Any:
    """Recursively remove known PII keys from arbitrary audit detail payloads."""
    if isinstance(obj, dict):
        return {
            k: _strip_pii_dict(v)
            for k, v in obj.items()
            if str(k).lower() not in _PII_DETAIL_KEYS
        }
    if isinstance(obj, list):
        return [_strip_pii_dict(item) for item in obj]
    return obj


def _require_admin_client(ctx: ToolContext) -> tuple[Any, str]:
    if not ctx.access_token:
        raise CatalogRequestError("Cần đăng nhập tài khoản Quản trị viên (ADMIN).")
    admin_client = getattr(ctx.catalog, "admin", None)
    if admin_client is None:
        raise CatalogRequestError("Admin operational tools are not configured.")
    return admin_client, ctx.access_token


async def _get_admin_dashboard(arguments: dict[str, Any], ctx: ToolContext) -> str:
    admin_client, token = _require_admin_client(ctx)
    data = await admin_client.get_dashboard(token)
    return serialize_tool_output(data)


async def _get_admin_system_health(arguments: dict[str, Any], ctx: ToolContext) -> str:
    admin_client, token = _require_admin_client(ctx)
    data = await admin_client.get_system_health(token)
    return serialize_tool_output(data)


async def _get_admin_ai_analytics(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _AiAnalyticsArgs.model_validate(arguments)
    admin_client, token = _require_admin_client(ctx)
    data = await admin_client.get_ai_overview(token, days=args.days, mode=args.mode)
    return serialize_tool_output(data)


async def _get_admin_pending_products(arguments: dict[str, Any], ctx: ToolContext) -> str:
    admin_client, token = _require_admin_client(ctx)
    items = await admin_client.list_pending_products(token)
    return serialize_tool_output({
        "pending_count": len(items),
        "items": [
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "shop_id": item.get("shop_id"),
                "status": item.get("status"),
            }
            for item in items[:20]
        ],
    })


async def _get_admin_pending_seller_applications(
    arguments: dict[str, Any], ctx: ToolContext
) -> str:
    admin_client, token = _require_admin_client(ctx)
    items = await admin_client.list_pending_seller_applications(token)
    return serialize_tool_output({
        "pending_count": len(items),
        "items": [
            {
                "id": item.get("id"),
                "shop_name": item.get("shop_name"),
                "slug": item.get("slug"),
                "business_type": item.get("business_type"),
                "status": item.get("status"),
                "created_at": item.get("created_at"),
            }
            for item in items[:20]
        ],
    })


async def _get_admin_product_detail(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _ProductIdArgs.model_validate(arguments)
    admin_client, token = _require_admin_client(ctx)
    raw = await admin_client.get_product_detail(token, str(args.product_id))
    variants = raw.get("variants") or []
    images = raw.get("images") or []
    return serialize_tool_output({
        "id": raw.get("id"),
        "name": raw.get("name"),
        "slug": raw.get("slug"),
        "status": raw.get("status"),
        "shop_id": raw.get("shop_id"),
        "shop_name": raw.get("shop_name"),
        "category_name": raw.get("category_name"),
        "brand_name": raw.get("brand_name"),
        "description": truncate_text(raw.get("description"), 500),
        "created_at": raw.get("created_at"),
        "image_count": len(images),
        "variant_count": len(variants),
        "variants": [
            {
                "id": v.get("id"),
                "sku": v.get("sku"),
                "price": v.get("price"),
                "is_active": v.get("is_active"),
            }
            for v in variants[:10]
            if isinstance(v, dict)
        ],
    })


async def _get_admin_shops(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _AdminShopsArgs.model_validate(arguments)
    admin_client, token = _require_admin_client(ctx)
    items = await admin_client.list_shops(
        token,
        page=args.page,
        page_size=args.page_size,
        status=args.status,
        search=args.search,
    )
    return serialize_tool_output({
        "returned_count": len(items),
        "page": args.page,
        "page_size": args.page_size,
        "status_filter": args.status,
        "items": [
            {
                "id": s.get("id"),
                "name": s.get("name"),
                "slug": s.get("slug"),
                "status": s.get("status"),
                "owner_id": s.get("owner_id"),
            }
            for s in items[:30]
            if isinstance(s, dict)
        ],
    })


async def _get_admin_shop_detail(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _ShopIdArgs.model_validate(arguments)
    admin_client, token = _require_admin_client(ctx)
    raw = await admin_client.get_shop_detail(token, str(args.shop_id))
    owner = raw.get("owner") if isinstance(raw.get("owner"), dict) else {}
    counts = raw.get("counts") if isinstance(raw.get("counts"), dict) else {}
    return serialize_tool_output({
        "id": raw.get("id"),
        "name": raw.get("name"),
        "slug": raw.get("slug"),
        "status": raw.get("status"),
        "is_on_vacation": raw.get("is_on_vacation"),
        "description": truncate_text(raw.get("description"), 400),
        "created_at": raw.get("created_at"),
        "owner": {
            "id": owner.get("id"),
            "full_name": owner.get("full_name"),
            "status": owner.get("status"),
        },
        "counts": {
            "products": counts.get("products", 0),
            "orders": counts.get("orders", 0),
        },
    })


async def _get_admin_orders(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _AdminOrdersArgs.model_validate(arguments)
    admin_client, token = _require_admin_client(ctx)
    data = await admin_client.list_orders(
        token,
        page=args.page,
        page_size=args.page_size,
        status=args.status,
        search=args.search,
    )
    items = data.get("items") or []
    return serialize_tool_output({
        "total": data.get("total", len(items)),
        "page": data.get("page", args.page),
        "page_size": data.get("page_size", args.page_size),
        "status_filter": args.status,
        "items": [
            {
                "id": o.get("id"),
                "order_number": o.get("order_number"),
                "status": o.get("status"),
                "total_amount": o.get("total_amount"),
                "created_at": o.get("created_at"),
            }
            for o in items[:30]
            if isinstance(o, dict)
        ],
    })


async def _get_admin_ai_turns(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _AdminAiTurnsArgs.model_validate(arguments)
    admin_client, token = _require_admin_client(ctx)
    data = await admin_client.list_ai_turns(
        token,
        page=args.page,
        page_size=args.page_size,
        mode=args.mode,
        status=args.status,
        error_type=args.error_type,
    )
    items = data.get("items") or []
    return serialize_tool_output({
        "total": data.get("total", len(items)),
        "page": data.get("page", args.page),
        "page_size": data.get("page_size", args.page_size),
        "available_error_types": data.get("available_error_types", []),
        "items": [
            {
                "id": t.get("id"),
                "trace_id": t.get("trace_id"),
                "mode": t.get("mode"),
                "status": t.get("status"),
                "error_type": t.get("error_type"),
                "model": t.get("model"),
                "prompt_version": t.get("prompt_version"),
                "duration_ms": t.get("duration_ms"),
                "tool_rounds": t.get("tool_rounds"),
                "tools_used": t.get("tools_used", []),
                "tool_errors": t.get("tool_errors", 0),
                "input_tokens": t.get("input_tokens", 0),
                "output_tokens": t.get("output_tokens", 0),
                "cached_tokens": t.get("cached_tokens", 0),
                "user_feedback": t.get("user_feedback"),
                "created_at": t.get("created_at"),
            }
            for t in items[:30]
            if isinstance(t, dict)
        ],
    })


async def _get_admin_audit_logs(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _AdminAuditLogsArgs.model_validate(arguments)
    admin_client, token = _require_admin_client(ctx)
    data = await admin_client.list_audit_logs(
        token,
        page=args.page,
        page_size=args.page_size,
        action=args.action,
        entity_type=args.entity_type,
    )
    items = data.get("items") or []
    return serialize_tool_output({
        "total": data.get("total", len(items)),
        "page": data.get("page", args.page),
        "page_size": data.get("page_size", args.page_size),
        "available_actions": data.get("available_actions", []),
        "available_entity_types": data.get("available_entity_types", []),
        "items": [
            {
                "id": entry.get("id"),
                "actor_id": entry.get("actor_id"),
                "actor_name": entry.get("actor_name"),
                "action": entry.get("action"),
                "entity_type": entry.get("entity_type"),
                "entity_id": entry.get("entity_id"),
                "detail": _strip_pii_dict(entry.get("detail") or {}),
                "created_at": entry.get("created_at"),
            }
            for entry in items[:30]
            if isinstance(entry, dict)
        ],
    })


async def _get_admin_recommendation_overview(
    arguments: dict[str, Any], ctx: ToolContext
) -> str:
    args = _RecommendationOverviewArgs.model_validate(arguments)
    admin_client, token = _require_admin_client(ctx)

    active_res, models_res, train_res, extract_res = await asyncio.gather(
        admin_client.get_active_recommendation_model(token),
        admin_client.list_recommendation_models(token),
        admin_client.list_recommendation_training_jobs(token, limit=args.jobs_limit),
        admin_client.list_recommendation_extraction_jobs(token, limit=args.jobs_limit),
        return_exceptions=True,
    )

    degraded: list[str] = []

    if isinstance(active_res, Exception):
        degraded.append(f"active_deployment: {active_res}")
        active_deployment = None
    else:
        active_deployment = active_res

    if isinstance(models_res, Exception):
        degraded.append(f"models: {models_res}")
        models: list[dict[str, Any]] = []
    else:
        models = [m for m in models_res[:10] if isinstance(m, dict)]

    def _compact_jobs(res: Any, label: str) -> list[dict[str, Any]]:
        if isinstance(res, Exception):
            degraded.append(f"{label}: {res}")
            return []
        return [
            {
                "job_id": j.get("job_id"),
                "status": j.get("status"),
                "stage": j.get("stage"),
                "dataset_id": j.get("dataset_id"),
                "lookback_days": j.get("lookback_days"),
                "error": truncate_text(j.get("error"), 200) if j.get("error") else None,
                "created_at": j.get("created_at"),
                "finished_at": j.get("finished_at"),
            }
            for j in res[: args.jobs_limit]
            if isinstance(j, dict)
        ]

    return serialize_tool_output({
        "active_deployment": active_deployment,
        "models_count": len(models),
        "models": models,
        "recent_training_jobs": _compact_jobs(train_res, "training_jobs"),
        "recent_extraction_jobs": _compact_jobs(extract_res, "extraction_jobs"),
        "degraded_sections": degraded,
    })


ADMIN_TOOL_REGISTRY = ToolRegistry([
    ToolSpec(
        name="get_admin_dashboard",
        description="Fetch platform-wide admin KPIs: users, shops, orders, products, pending moderation, and 7d AI turns.",
        args_model=None,
        handler=_get_admin_dashboard,
        status_message="Đang tải tổng quan toàn sàn…",
    ),
    ToolSpec(
        name="get_admin_system_health",
        description="Check live health and latency of Backend, PostgreSQL, AI Agent, Recommendation API, MinIO, Recommendation DB, and Worker.",
        args_model=None,
        handler=_get_admin_system_health,
        status_message="Đang kiểm tra sức khỏe hệ thống…",
    ),
    ToolSpec(
        name="get_admin_ai_analytics",
        description="Fetch AI Assistant operational metrics (turns, latency, error rate, token usage, user satisfaction rate).",
        args_model=_AiAnalyticsArgs,
        handler=_get_admin_ai_analytics,
        status_message="Đang tổng hợp thống kê AI Assistant…",
    ),
    ToolSpec(
        name="get_admin_pending_products",
        description="List products currently awaiting admin moderation review.",
        args_model=None,
        handler=_get_admin_pending_products,
        status_message="Đang tải hàng đợi kiểm duyệt sản phẩm…",
    ),
    ToolSpec(
        name="get_admin_pending_seller_applications",
        description="List pending seller shop registration applications awaiting admin review (no applicant PII).",
        args_model=None,
        handler=_get_admin_pending_seller_applications,
        status_message="Đang tải hàng đợi hồ sơ mở gian hàng…",
    ),
    ToolSpec(
        name="get_admin_product_detail",
        description="Inspect moderation details of a specific product (description, shop, category, variants, image count) by verified product_id.",
        args_model=_ProductIdArgs,
        handler=_get_admin_product_detail,
        status_message="Đang xem chi tiết sản phẩm cần kiểm duyệt…",
    ),
    ToolSpec(
        name="get_admin_shops",
        description="List platform shops with optional status (active/suspended) or name/slug search filter.",
        args_model=_AdminShopsArgs,
        handler=_get_admin_shops,
        status_message="Đang tải danh sách gian hàng toàn sàn…",
    ),
    ToolSpec(
        name="get_admin_shop_detail",
        description="Inspect a specific shop's operational profile (status, vacation mode, product/order counts; owner PII redacted) by verified shop_id.",
        args_model=_ShopIdArgs,
        handler=_get_admin_shop_detail,
        status_message="Đang xem chi tiết gian hàng…",
    ),
    ToolSpec(
        name="get_admin_orders",
        description="List recent platform-wide orders with optional status or order_number filter (buyer email redacted).",
        args_model=_AdminOrdersArgs,
        handler=_get_admin_orders,
        status_message="Đang tải danh sách đơn hàng toàn sàn…",
    ),
    ToolSpec(
        name="get_admin_ai_turns",
        description="Inspect recent AI Assistant turn traces (metrics-only: status, error_type, latency, tools_used, feedback) for troubleshooting.",
        args_model=_AdminAiTurnsArgs,
        handler=_get_admin_ai_turns,
        status_message="Đang tra cứu nhật ký lượt chạy AI…",
    ),
    ToolSpec(
        name="get_admin_audit_logs",
        description="Inspect recent platform admin audit logs (action, entity_type, actor_name, detail; actor emails redacted).",
        args_model=_AdminAuditLogsArgs,
        handler=_get_admin_audit_logs,
        status_message="Đang tải nhật ký quản trị (audit logs)…",
    ),
    ToolSpec(
        name="get_admin_recommendation_overview",
        description="Check MLOps Recommendation status: active deployed model, registered models, and recent dataset extraction & training jobs.",
        args_model=_RecommendationOverviewArgs,
        handler=_get_admin_recommendation_overview,
        status_message="Đang kiểm tra trạng thái hệ gợi ý MLOps…",
    ),
])
