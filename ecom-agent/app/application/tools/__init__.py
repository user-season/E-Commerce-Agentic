"""Customer, seller, and catalog tool registries and OpenAI definitions."""

from app.application.prompts import SELLER_SYSTEM_PROMPT, SYSTEM_PROMPT
from app.application.tool_registry import ToolRegistry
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


def _combine_registries(*registries: ToolRegistry) -> ToolRegistry:
    specs = []
    for registry in registries:
        for name in registry.names():
            spec = registry.get(name)
            if spec is not None:
                specs.append(spec)
    return ToolRegistry(specs)


def build_default_tool_registry() -> ToolRegistry:
    """Create the customer-facing read-only registry, preserving tool order."""
    return _combine_registries(CATALOG_TOOL_REGISTRY, CUSTOMER_TOOL_REGISTRY)


DEFAULT_TOOL_REGISTRY = build_default_tool_registry()
CHAT_TOOLS = DEFAULT_TOOL_REGISTRY.definitions()

__all__ = [
    "CHAT_TOOLS",
    "CUSTOMER_CHAT_TOOLS",
    "CUSTOMER_TOOL_REGISTRY",
    "DEFAULT_TOOL_REGISTRY",
    "SEARCH_TOOL",
    "SELLER_CHAT_TOOLS",
    "SELLER_SYSTEM_PROMPT",
    "SELLER_TOOL_REGISTRY",
    "SYSTEM_PROMPT",
    "build_catalog_tool_registry",
    "build_customer_tool_registry",
    "build_default_tool_registry",
    "build_seller_tool_registry",
]
