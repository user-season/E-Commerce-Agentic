"""HITL proposal tools that attach a PendingAction without mutating backend state."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.application.tool_registry import ToolContext, ToolRegistry, ToolSpec, serialize_tool_output
from app.domain.actions import PendingAction


class _AddToCartArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variant_id: UUID
    product_name: str = Field(min_length=1, max_length=200)
    quantity: int = Field(default=1, ge=1, le=99)


class _ToggleWishlistArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: UUID
    product_name: str = Field(min_length=1, max_length=200)
    add: bool = True


class _FollowShopArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shop_id: UUID
    shop_name: str = Field(min_length=1, max_length=200)
    follow: bool = True


class _CancelOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shop_order_id: UUID
    order_number: str = Field(min_length=1, max_length=80)


class _AdvanceOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shop_order_id: UUID
    order_number: str = Field(min_length=1, max_length=80)
    next_step_label: str = Field(min_length=2, max_length=120)


class _ReplyReviewArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shop_id: UUID
    review_id: UUID
    reply: str = Field(min_length=2, max_length=1000)


class _SendMessageArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: UUID
    customer_name: str = Field(min_length=1, max_length=150)
    body: str = Field(min_length=1, max_length=2000)


class _AdjustStockArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variant_id: UUID
    sku: str = Field(min_length=1, max_length=100)
    delta: int = Field(ge=-1_000_000, le=1_000_000)
    reason: str = Field(min_length=3, max_length=200)


def _queue(ctx: ToolContext, action: PendingAction) -> str:
    ctx.pending_action = action
    return serialize_tool_output({
        "proposed": True,
        "action_type": action.action_type,
        "title": action.title,
        "summary": action.summary,
        "note": "Hành động chỉ được đề xuất và đang chờ người dùng bấm Xác nhận trên giao diện.",
    })


async def _propose_add_to_cart(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _AddToCartArgs.model_validate(arguments)
    return _queue(ctx, PendingAction(
        action_type="add_to_cart",
        title="Thêm vào giỏ hàng",
        summary=f"Thêm {args.quantity} × {args.product_name} vào giỏ hàng của bạn.",
        payload={"variant_id": str(args.variant_id), "quantity": args.quantity},
    ))


async def _propose_toggle_wishlist(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _ToggleWishlistArgs.model_validate(arguments)
    verb = "Thêm" if args.add else "Xóa"
    return _queue(ctx, PendingAction(
        action_type="toggle_wishlist",
        title=f"{verb} sản phẩm yêu thích",
        summary=f"{verb} '{args.product_name}' {'vào' if args.add else 'khỏi'} danh sách yêu thích.",
        payload={"product_id": str(args.product_id), "add": args.add},
    ))


async def _propose_follow_shop(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _FollowShopArgs.model_validate(arguments)
    verb = "Theo dõi" if args.follow else "Bỏ theo dõi"
    return _queue(ctx, PendingAction(
        action_type="follow_shop",
        title=f"{verb} cửa hàng",
        summary=f"{verb} gian hàng {args.shop_name}.",
        payload={"shop_id": str(args.shop_id), "follow": args.follow},
    ))


async def _propose_cancel_order(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _CancelOrderArgs.model_validate(arguments)
    return _queue(ctx, PendingAction(
        action_type="cancel_shop_order",
        title=f"Hủy đơn hàng {args.order_number}",
        summary=f"Xác nhận hủy phần đơn hàng {args.order_number} (chỉ áp dụng khi chưa giao vận).",
        payload={"shop_order_id": str(args.shop_order_id)},
    ))


async def _propose_advance_order(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _AdvanceOrderArgs.model_validate(arguments)
    return _queue(ctx, PendingAction(
        action_type="advance_shop_order",
        title=f"Cập nhật đơn {args.order_number}",
        summary=f"Chuyển đơn hàng {args.order_number} sang bước: {args.next_step_label}.",
        payload={"shop_order_id": str(args.shop_order_id)},
    ))


async def _propose_reply_review(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _ReplyReviewArgs.model_validate(arguments)
    return _queue(ctx, PendingAction(
        action_type="reply_review",
        title="Gửi phản hồi đánh giá",
        summary=f"Phản hồi đánh giá: \"{args.reply[:180]}\"",
        payload={
            "shop_id": str(args.shop_id),
            "review_id": str(args.review_id),
            "reply": args.reply,
        },
    ))


async def _propose_send_message(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _SendMessageArgs.model_validate(arguments)
    return _queue(ctx, PendingAction(
        action_type="send_conversation_reply",
        title=f"Gửi tin nhắn tới {args.customer_name}",
        summary=f"Nội dung: \"{args.body[:180]}\"",
        payload={"conversation_id": str(args.conversation_id), "body": args.body},
    ))


async def _propose_adjust_stock(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = _AdjustStockArgs.model_validate(arguments)
    return _queue(ctx, PendingAction(
        action_type="adjust_variant_stock",
        title=f"Điều chỉnh tồn kho SKU {args.sku}",
        summary=f"Điều chỉnh {args.delta:+d} sản phẩm cho SKU {args.sku}. Lý do: {args.reason}",
        payload={"variant_id": str(args.variant_id), "delta": args.delta, "reason": args.reason},
    ))


CUSTOMER_PROPOSAL_REGISTRY = ToolRegistry([
    ToolSpec(
        name="propose_add_to_cart",
        description="Propose adding a verified product variant to the customer's cart. User must confirm.",
        args_model=_AddToCartArgs,
        handler=_propose_add_to_cart,
        status_message="Đang chuẩn bị đề xuất thêm vào giỏ…",
        parallel_safe=False,
    ),
    ToolSpec(
        name="propose_toggle_wishlist",
        description="Propose adding or removing a verified product in the customer's wishlist. User must confirm.",
        args_model=_ToggleWishlistArgs,
        handler=_propose_toggle_wishlist,
        status_message="Đang chuẩn bị cập nhật yêu thích…",
        parallel_safe=False,
    ),
    ToolSpec(
        name="propose_follow_shop",
        description="Propose following or unfollowing a verified shop. User must confirm.",
        args_model=_FollowShopArgs,
        handler=_propose_follow_shop,
        status_message="Đang chuẩn bị theo dõi cửa hàng…",
        parallel_safe=False,
    ),
    ToolSpec(
        name="propose_cancel_order",
        description="Propose cancelling an eligible PENDING/CONFIRMED shop order. User must confirm.",
        args_model=_CancelOrderArgs,
        handler=_propose_cancel_order,
        status_message="Đang chuẩn bị yêu cầu hủy đơn…",
        parallel_safe=False,
    ),
])

SELLER_PROPOSAL_REGISTRY = ToolRegistry([
    ToolSpec(
        name="propose_advance_order",
        description="Propose advancing a seller shop order to the next fulfillment stage. Seller must confirm.",
        args_model=_AdvanceOrderArgs,
        handler=_propose_advance_order,
        status_message="Đang chuẩn bị cập nhật đơn hàng…",
        parallel_safe=False,
    ),
    ToolSpec(
        name="propose_reply_review",
        description="Propose posting a reply to a customer product review. Seller must confirm.",
        args_model=_ReplyReviewArgs,
        handler=_propose_reply_review,
        status_message="Đang chuẩn bị phản hồi đánh giá…",
        parallel_safe=False,
    ),
    ToolSpec(
        name="propose_send_message",
        description="Propose sending a drafted message to a buyer conversation. Seller must confirm.",
        args_model=_SendMessageArgs,
        handler=_propose_send_message,
        status_message="Đang chuẩn bị gửi tin nhắn…",
        parallel_safe=False,
    ),
    ToolSpec(
        name="propose_adjust_stock",
        description="Propose adjusting stock quantity for a seller SKU with a reason. Seller must confirm.",
        args_model=_AdjustStockArgs,
        handler=_propose_adjust_stock,
        status_message="Đang chuẩn bị điều chỉnh tồn kho…",
        parallel_safe=False,
    ),
])
