from app.application.tools import (
    CHAT_TOOLS,
    DEFAULT_TOOL_REGISTRY,
    SEARCH_TOOL,
    SELLER_CHAT_TOOLS,
    SELLER_TOOL_REGISTRY,
)


def test_tool_package_exports_customer_and_seller_registries() -> None:
    assert len(DEFAULT_TOOL_REGISTRY.names()) == 15
    assert DEFAULT_TOOL_REGISTRY.names() == [
        "search_products",
        "get_product_detail",
        "compare_products",
        "get_product_reviews",
        "search_shops",
        "get_catalog_metadata",
        "get_recommendations",
        "get_my_cart",
        "get_my_orders",
        "get_order_detail",
        "get_my_addresses",
        "get_checkout_quote",
        "get_my_wishlist",
        "get_my_followed_shops",
        "get_store_policy",
    ]
    assert CHAT_TOOLS == DEFAULT_TOOL_REGISTRY.definitions()
    assert SEARCH_TOOL == DEFAULT_TOOL_REGISTRY.definition("search_products")
    assert SELLER_CHAT_TOOLS == SELLER_TOOL_REGISTRY.definitions()
    assert len(SELLER_CHAT_TOOLS) == 13


def test_get_order_detail_schema_uses_order_id() -> None:
    schema = DEFAULT_TOOL_REGISTRY.definition("get_order_detail")["parameters"]

    assert schema["required"] == ["order_id"]
    assert "order_id" in schema["properties"]
    assert "product_id" not in schema["properties"]
