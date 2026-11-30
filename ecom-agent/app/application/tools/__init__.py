"""Customer, seller, guest, admin, and HITL proposal tool registries."""

from app.application.actions.proposals import (
    CUSTOMER_PROPOSAL_REGISTRY,
    SELLER_PROPOSAL_REGISTRY,
)
from app.application.prompts import SELLER_SYSTEM_PROMPT, SYSTEM_PROMPT
from app.application.tool_registry import ToolRegistry
from app.application.tools.admin import ADMIN_TOOL_REGISTRY
from app.application.tools.catalog import (
    CATALOG_TOOL_REGISTRY,
    SEARCH_TOOL,
    build_catalog_tool_registry,
)
from app.application.tools.customer import (
    CUSTOMER_CHAT_TOOLS,
    CUSTOMER_TOOL_REGISTRY,
    build_customer_tool_registry,
)
from app.application.tools.seller import (
    SELLER_CHAT_TOOLS,
    SELLER_TOOL_REGISTRY,
    build_seller_tool_registry,
)


def build_default_tool_registry() -> ToolRegistry:
    """Create the customer-facing read-only registry, preserving tool order."""
    return ToolRegistry.merge(CATALOG_TOOL_REGISTRY, CUSTOMER_TOOL_REGISTRY)


def build_guest_tool_registry() -> ToolRegistry:
    """Create the public unauthenticated guest registry."""
    public_catalog = CATALOG_TOOL_REGISTRY.subset([
        "search_products",
        "get_product_detail",
        "compare_products",
        "get_product_reviews",
        "search_shops",
        "get_catalog_metadata",
    ])
    policy_only = CUSTOMER_TOOL_REGISTRY.subset(["get_store_policy"])
    return ToolRegistry.merge(public_catalog, policy_only)


DEFAULT_TOOL_REGISTRY = build_default_tool_registry()
CUSTOMER_ACTION_TOOL_REGISTRY = ToolRegistry.merge(
    DEFAULT_TOOL_REGISTRY, CUSTOMER_PROPOSAL_REGISTRY
)
SELLER_ACTION_TOOL_REGISTRY = ToolRegistry.merge(
    SELLER_TOOL_REGISTRY, SELLER_PROPOSAL_REGISTRY
)
GUEST_TOOL_REGISTRY = build_guest_tool_registry()
CHAT_TOOLS = DEFAULT_TOOL_REGISTRY.definitions()

__all__ = [
    "ADMIN_TOOL_REGISTRY",
    "CHAT_TOOLS",
    "CUSTOMER_ACTION_TOOL_REGISTRY",
    "CUSTOMER_CHAT_TOOLS",
    "CUSTOMER_PROPOSAL_REGISTRY",
    "CUSTOMER_TOOL_REGISTRY",
    "DEFAULT_TOOL_REGISTRY",
    "GUEST_TOOL_REGISTRY",
    "SEARCH_TOOL",
    "SELLER_ACTION_TOOL_REGISTRY",
    "SELLER_CHAT_TOOLS",
    "SELLER_PROPOSAL_REGISTRY",
    "SELLER_SYSTEM_PROMPT",
    "SELLER_TOOL_REGISTRY",
    "SYSTEM_PROMPT",
    "build_catalog_tool_registry",
    "build_customer_tool_registry",
    "build_default_tool_registry",
    "build_guest_tool_registry",
    "build_seller_tool_registry",
]
