"""Read-only customer account and policy tool definitions and handlers."""

from __future__ import annotations

from typing import Any

from app.application.hydration import (
    compact_order_page,
    compact_product_detail,
    compact_shop_card,
    hydrate_products,
    hydrate_shops,
)
from app.application.tool_registry import (
    ToolContext,
    ToolRegistry,
    ToolSpec,
    serialize_tool_output,
)
from app.domain.chat import RecentItem
from app.domain.customer import (
    CheckoutQuoteArgs,
    MyOrdersArgs,
    OrderDetailArgs,
    StorePolicyArgs,
)
from app.domain.policies import lookup_store_policy


async def _handle_get_my_cart(arguments: dict[str, Any], ctx: ToolContext) -> str:
    del arguments
    result = await ctx.catalog.get_cart(access_token=ctx.access_token)
    return serialize_tool_output(result)


async def _handle_get_my_orders(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = MyOrdersArgs.model_validate(arguments)
    result = await ctx.catalog.get_orders(args, access_token=ctx.access_token)
    return serialize_tool_output(compact_order_page(result))


async def _handle_get_order_detail(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = OrderDetailArgs.model_validate(arguments)
    result = await ctx.catalog.get_order_detail(str(args.order_id), access_token=ctx.access_token)
    return serialize_tool_output(result)


async def _handle_get_my_addresses(arguments: dict[str, Any], ctx: ToolContext) -> str:
    del arguments
    result = await ctx.catalog.get_addresses(access_token=ctx.access_token)
    return serialize_tool_output(result)


async def _handle_get_checkout_quote(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = CheckoutQuoteArgs.model_validate(arguments)
    result = await ctx.catalog.get_checkout_quote(args, access_token=ctx.access_token)
    return serialize_tool_output(result)


async def _handle_get_my_wishlist(arguments: dict[str, Any], ctx: ToolContext) -> str:
    del arguments
    product_ids = await ctx.catalog.get_wishlist(access_token=ctx.access_token)
    details, missing = await hydrate_products(ctx.catalog, product_ids)
    for detail in details:
        ctx.products[detail.id] = detail
    if details:
        ctx.state = ctx.state.model_copy(update={
            "result_ids": [detail.id for detail in details[:20]],
            "recent_products": [
                RecentItem(id=detail.id, name=detail.name) for detail in details[:20]
            ],
        })
    return serialize_tool_output({
        "total": len(product_ids),
        "product_ids": [str(pid) for pid in product_ids],
        "items": [compact_product_detail(detail) for detail in details],
        "unavailable_product_ids": [str(pid) for pid in missing],
    })


async def _handle_get_my_followed_shops(arguments: dict[str, Any], ctx: ToolContext) -> str:
    del arguments
    shop_ids = await ctx.catalog.get_followed_shops(access_token=ctx.access_token)
    shops, missing = await hydrate_shops(ctx.catalog, shop_ids)
    for shop in shops:
        ctx.shops[shop.id] = shop
    if shops:
        ctx.state = ctx.state.model_copy(update={
            "recent_shops": [
                RecentItem(id=shop.id, name=shop.name) for shop in shops[:20]
            ],
        })
    return serialize_tool_output({
        "total": len(shop_ids),
        "shop_ids": [str(sid) for sid in shop_ids],
        "items": [compact_shop_card(shop) for shop in shops],
        "unavailable_shop_ids": [str(sid) for sid in missing],
    })


async def _handle_get_store_policy(arguments: dict[str, Any], ctx: ToolContext) -> str:
    del ctx
    args = StorePolicyArgs.model_validate(arguments)
    return serialize_tool_output(lookup_store_policy(args.topic))


def build_customer_tool_registry() -> ToolRegistry:
    """Create the authenticated customer account and policy ToolRegistry."""
    return ToolRegistry([
        ToolSpec(
            name="get_my_cart",
            description="Inspect the authenticated customer's current shopping cart items, quantities, available stock, and subtotal.",
            args_model=None,
            handler=_handle_get_my_cart,
            status_message="Đang kiểm tra giỏ hàng của bạn…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_my_orders",
            description="List the authenticated customer's recent orders with order numbers, statuses, totals, and item summaries.",
            args_model=MyOrdersArgs,
            handler=_handle_get_my_orders,
            status_message="Đang tra cứu đơn hàng của bạn…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_order_detail",
            description="Get detailed shop-order statuses and items for one of the customer's orders using a verified order_id.",
            args_model=OrderDetailArgs,
            handler=_handle_get_order_detail,
            status_message="Đang xem chi tiết đơn hàng…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_my_addresses",
            description="List the authenticated customer's saved shipping address IDs and regions (for checkout quote estimation).",
            args_model=None,
            handler=_handle_get_my_addresses,
            status_message="Đang kiểm tra địa chỉ giao hàng…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_checkout_quote",
            description=(
                "Compute the authoritative shipping fee and checkout total for selected cart_item_ids and a saved address_id. "
                "Always use this instead of estimating shipping fees manually."
            ),
            args_model=CheckoutQuoteArgs,
            handler=_handle_get_checkout_quote,
            status_message="Đang tính phí giao hàng và tổng thanh toán…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_my_wishlist",
            description="List and hydrate products saved in the authenticated customer's wishlist.",
            args_model=None,
            handler=_handle_get_my_wishlist,
            status_message="Đang xem danh sách yêu thích…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_my_followed_shops",
            description="List active shops followed by the authenticated customer.",
            args_model=None,
            handler=_handle_get_my_followed_shops,
            status_message="Đang xem danh sách cửa hàng bạn đang theo dõi…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_store_policy",
            description="Look up approved platform policies and FAQs (shipping, returns, cancellation, payment, warranty, privacy).",
            args_model=StorePolicyArgs,
            handler=_handle_get_store_policy,
            status_message="Đang tra cứu chính sách của sàn…",
            parallel_safe=True,
        ),
    ])


CUSTOMER_TOOL_REGISTRY = build_customer_tool_registry()
CUSTOMER_CHAT_TOOLS = CUSTOMER_TOOL_REGISTRY.definitions()
