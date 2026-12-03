"""Declarative agent mode profiles decoupling ChatService from hardcoded mode branches."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from app.application.prompts import (
    SELLER_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    build_customer_system_prompt,
    build_seller_system_prompt,
)
from app.application.prompts_modes import ADMIN_SYSTEM_PROMPT
from app.application.response_builder import FINAL_RESPONSE_FORMAT
from app.application.tool_registry import ToolRegistry
from app.application.tools import (
    ADMIN_TOOL_REGISTRY,
    CUSTOMER_ACTION_TOOL_REGISTRY,
    DEFAULT_TOOL_REGISTRY,
    SELLER_ACTION_TOOL_REGISTRY,
    SELLER_TOOL_REGISTRY,
)

_CUSTOMER_HITL_BOUNDARY = (
    "ACTION BOUNDARY (READ-ONLY + HITL PROPOSALS): Never access a database, construct arbitrary URLs/HTTP "
    "methods, or execute any write action directly. "
    "You CANNOT place/checkout orders, process payments, or edit account addresses — whenever a customer asks "
    "to place/buy an order directly (e.g. 'đặt mua ngay'), politely refuse ('không thể tự đặt hàng') and "
    "guide them to complete checkout directly on the NAOH Shop UI. "
    "For the 4 supported HITL actions (adding a verified variant to cart, toggling wishlist, following a shop, "
    "or cancelling a specific eligible PENDING/CONFIRMED order), call the matching propose_* tool using "
    "verified IDs first so the UI renders a confirmation card, and never claim the action is already executed "
    "before the customer clicks Confirm."
)
_SELLER_HITL_BOUNDARY = (
    "ACTION BOUNDARY (READ-ONLY + HITL PROPOSALS): Never execute any write action directly. "
    "You CANNOT bulk-confirm all orders automatically, cancel orders, create/edit/submit/delete products, or "
    "toggle vacation mode — when asked for unsupported or bulk mutations, politely refuse ('không thể tự...') "
    "and guide the seller to Seller Center screens formatted as Markdown links with descriptive labels, e.g. "
    "[Đơn hàng](/seller/orders), [Sản phẩm](/seller/products), [Cài đặt cửa hàng](/seller/shop), "
    "[Hộp thư](/seller/messages), [Đăng ký gian hàng](/seller/register). "
    "When a seller explicitly asks to advance one specific order, reply to a specific review, send a drafted "
    "reply to a customer, or adjust stock for a specific SKU, call the matching propose_* tool (using verified "
    "IDs first) so Seller Center renders a confirmation card, and never claim the action is already executed "
    "before confirmation. If the seller asks to propose a stock adjustment for a SKU after checking low stock "
    "and get_seller_low_stock(threshold=5) returns empty, inspect an active shop product via get_seller_products "
    "and get_seller_product_detail to resolve a verified variant_id/sku and call propose_adjust_stock (while "
    "honestly noting no SKU is currently <= 5). If the seller asks to propose replying to a review and the first "
    "inspected product has 0 reviews, check get_seller_analytics (lowest_rated_products with review_count > 0) "
    "and get_product_reviews to locate an actual review_id before calling propose_reply_review."
)


@dataclass(frozen=True)
class AgentProfile:
    """Declarative configuration for a single assistant mode (customer, seller, admin, guest)."""

    mode: str
    system_prompt: str
    tool_registry: ToolRegistry
    response_format: dict[str, Any] = field(default_factory=lambda: FINAL_RESPONSE_FORMAT)
    requires_auth: bool = True
    max_tool_rounds: int | None = None


class AgentProfileRegistry:
    """Registry mapping mode identifiers to their AgentProfile."""

    def __init__(self, profiles: Iterable[AgentProfile] | None = None) -> None:
        self._profiles: dict[str, AgentProfile] = {}
        for profile in profiles or ():
            self.register(profile)

    def register(self, profile: AgentProfile) -> None:
        if profile.mode in self._profiles:
            raise ValueError(f"Duplicate agent profile registration: {profile.mode}")
        self._profiles[profile.mode] = profile

    def get(self, mode: str) -> AgentProfile | None:
        return self._profiles.get(mode)

    def resolve(self, mode: str) -> AgentProfile:
        profile = self._profiles.get(mode)
        if profile is None:
            raise ValueError(f"Unsupported assistant mode: {mode}")
        return profile

    def modes(self) -> list[str]:
        return list(self._profiles.keys())


def build_default_profile_registry(
    *,
    customer_tools: ToolRegistry | None = None,
    seller_tools: ToolRegistry | None = None,
    include_action_proposals: bool = False,
) -> AgentProfileRegistry:
    """Build the registry containing `customer`, `seller`, `admin`, and `guest` profiles."""
    resolved_customer_tools = customer_tools or (
        CUSTOMER_ACTION_TOOL_REGISTRY if include_action_proposals else DEFAULT_TOOL_REGISTRY
    )
    resolved_seller_tools = seller_tools or (
        SELLER_ACTION_TOOL_REGISTRY if include_action_proposals else SELLER_TOOL_REGISTRY
    )
    customer_prompt = (
        build_customer_system_prompt(
            allowed_tools=resolved_customer_tools.names(),
            tool_intro_override="Use only the fixed read-only and HITL proposal tools",
            readonly_boundary_override=_CUSTOMER_HITL_BOUNDARY,
        )
        if include_action_proposals and customer_tools is None
        else SYSTEM_PROMPT
    )
    seller_prompt = (
        build_seller_system_prompt(
            allowed_tools=resolved_seller_tools.names(),
            tool_intro_override="Use only the fixed read-only and HITL proposal seller tools",
            readonly_boundary_override=_SELLER_HITL_BOUNDARY,
        )
        if include_action_proposals and seller_tools is None
        else SELLER_SYSTEM_PROMPT
    )

    return AgentProfileRegistry([
        AgentProfile(
            mode="customer",
            system_prompt=customer_prompt,
            tool_registry=resolved_customer_tools,
        ),
        AgentProfile(
            mode="seller",
            system_prompt=seller_prompt,
            tool_registry=resolved_seller_tools,
        ),
        AgentProfile(
            mode="admin",
            system_prompt=ADMIN_SYSTEM_PROMPT,
            tool_registry=ADMIN_TOOL_REGISTRY,
        ),
    ])
