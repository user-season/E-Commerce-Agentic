"""Read-only operational tools for the Admin Operations Copilot mode."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.application.tool_registry import ToolContext, ToolRegistry, ToolSpec, serialize_tool_output
from app.infrastructure.backend.errors import CatalogRequestError


class _AiAnalyticsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    days: Literal[1, 7, 30, 90] = 7
    mode: Literal["all", "customer", "seller", "admin"] = "all"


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
])
