"""Lightweight Vietnamese intent router for dynamic tool scoping."""

from __future__ import annotations

import re

from app.application.tool_registry import ToolRegistry
from app.domain.chat import ChatMode, ConversationState

_POLICY_RE = re.compile(
    r"\b(chính sách|đổi trả|hoàn tiền|bảo hành|vận chuyển|phí ship|thanh toán|cod|bảo mật|quyền riêng tư)\b",
    re.IGNORECASE,
)
_ORDER_RE = re.compile(
    r"\b(đơn hàng|đơn mua|vận đơn|giao hàng|hủy đơn|giỏ hàng|địa chỉ|báo giá|checkout|thanh toán đơn)\b",
    re.IGNORECASE,
)
_SHOPPING_RE = re.compile(
    r"\b(tìm|gợi ý|so sánh|sản phẩm|mua|giá|rẻ|đắt|bán chạy|đánh giá|review|shop|cửa hàng|yêu thích|theo dõi|còn hàng|size|màu)\b",
    re.IGNORECASE,
)

POLICY_TOOLS = ("get_store_policy",)
ORDER_TOOLS = (
    "get_my_cart",
    "get_my_orders",
    "get_order_detail",
    "get_my_addresses",
    "get_checkout_quote",
    "get_store_policy",
    "propose_cancel_order",
    "propose_add_to_cart",
)
SHOPPING_TOOLS = (
    "search_products",
    "get_product_detail",
    "compare_products",
    "get_product_reviews",
    "search_shops",
    "get_catalog_metadata",
    "get_recommendations",
    "get_my_wishlist",
    "get_my_followed_shops",
    "get_my_cart",
    "propose_add_to_cart",
    "propose_toggle_wishlist",
    "propose_follow_shop",
)


def scope_tools_for_message(
    *,
    mode: ChatMode,
    message: str,
    state: ConversationState,
    registry: ToolRegistry,
) -> ToolRegistry:
    """Narrow customer tool definitions when intent is unambiguous to save input tokens."""
    if mode != "customer":
        return registry

    has_policy = bool(_POLICY_RE.search(message))
    has_order = bool(_ORDER_RE.search(message))
    has_shopping = bool(_SHOPPING_RE.search(message)) or bool(state.recent_products)

    matched = sum((has_policy, has_order, has_shopping))
    if matched != 1:
        return registry

    if has_policy:
        names = [name for name in POLICY_TOOLS if registry.get(name) is not None]
        return registry.subset(names) if names else registry
    if has_order:
        names = [name for name in ORDER_TOOLS if registry.get(name) is not None]
        return registry.subset(names) if names else registry
    if has_shopping:
        names = [name for name in SHOPPING_TOOLS if registry.get(name) is not None]
        return registry.subset(names) if names else registry
    return registry
