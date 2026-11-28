"""PII and payload sanitization helpers for backend responses sent to the LLM."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.domain.seller import (
    SanitizedSellerOrder,
    SanitizedSellerOrderItem,
    SanitizedSellerOrderPage,
    SanitizedShopConversation,
    SanitizedShopMessage,
    SellerProductDetailSummary,
)


def sanitize_region(address: Any) -> dict[str, str]:
    """Keep only administrative region fields, stripping street/phone/email PII."""
    if not isinstance(address, dict):
        return {}
    return {
        key: str(address[key])
        for key in ("province", "district", "ward")
        if address.get(key)
    }


def truncate_text(text: Any, limit: int) -> str:
    """Trim and bound free-form text to prevent prompt bloat."""
    raw = str(text or "").strip()
    return raw if len(raw) <= limit else raw[:limit].rstrip() + "…"


def sanitize_customer_order_detail(payload: dict[str, Any]) -> dict[str, Any]:
    """Strip personal street address details from a customer order detail payload."""
    address = payload.get("shipping_address")
    sanitized_address = (
        {
            key: address[key]
            for key in ("province", "district", "ward")
            if isinstance(address, dict) and key in address
        }
        if isinstance(address, dict)
        else {}
    )
    return {
        "order": payload.get("order"),
        "shop_orders": payload.get("shop_orders", []),
        "shipping_region": sanitized_address,
    }


def sanitize_seller_product_detail(
    detail: SellerProductDetailSummary,
    *,
    max_description_chars: int = 800,
    max_images: int = 3,
) -> SellerProductDetailSummary:
    """Return a bounded copy of seller product detail suitable for LLM context."""
    updates: dict[str, Any] = {}
    if detail.description and len(detail.description) > max_description_chars:
        updates["description"] = truncate_text(detail.description, max_description_chars)
    if len(detail.images) > max_images:
        updates["images"] = detail.images[:max_images]
    return detail.model_copy(update=updates) if updates else detail


def sanitize_seller_order_page(payload: dict[str, Any]) -> SanitizedSellerOrderPage:
    """Validate and redact buyer PII from a paginated seller orders response."""
    sanitized_items: list[SanitizedSellerOrder] = []
    for raw in payload["items"]:
        if not isinstance(raw, dict):
            continue
        sanitized_items.append(
            SanitizedSellerOrder(
                id=UUID(str(raw["id"])),
                order_id=UUID(str(raw["order_id"])),
                order_number=str(raw.get("order_number", "")),
                status=str(raw.get("status", "")),
                subtotal_amount=raw["subtotal_amount"],
                customer_name=str(raw.get("customer_name") or "Khách hàng"),
                shipping_region=sanitize_region(raw.get("shipping_address")),
                items=[
                    SanitizedSellerOrderItem.model_validate(line)
                    for line in (raw.get("items") or [])
                ],
            )
        )
    return SanitizedSellerOrderPage(
        items=sanitized_items,
        page=int(payload["page"]),
        page_size=int(payload["page_size"]),
        total=int(payload["total"]),
        total_pages=int(payload["total_pages"]),
    )


def sanitize_seller_conversations(payload: list[Any]) -> list[SanitizedShopConversation]:
    """Validate and bound recent inbox messages for a seller shop."""
    conversations: list[SanitizedShopConversation] = []
    for raw in payload:
        if not isinstance(raw, dict):
            continue
        customer_id = str(raw.get("customer_id", ""))
        raw_messages = raw.get("messages") or []
        recent_messages = raw_messages[-10:] if isinstance(raw_messages, list) else []
        conversations.append(
            SanitizedShopConversation(
                id=UUID(str(raw["id"])),
                shop_id=UUID(str(raw["shop_id"])),
                shop_name=str(raw.get("shop_name") or ""),
                customer_name=str(raw.get("customer_name") or "Khách hàng"),
                messages=[
                    SanitizedShopMessage(
                        id=UUID(str(msg["id"])),
                        sender_role="customer" if str(msg.get("sender_id", "")) == customer_id else "shop",
                        sender_name=str(msg.get("sender_name") or ""),
                        body=truncate_text(msg.get("body"), 500),
                        created_at=str(msg.get("created_at") or ""),
                    )
                    for msg in recent_messages
                    if isinstance(msg, dict)
                ],
            )
        )
    return conversations


def sanitize_conversation_messages(
    payload: list[Any],
    *,
    customer_id: str | None = None,
) -> list[dict[str, Any]]:
    """Sanitize and bound messages inside a shop-buyer conversation."""
    messages: list[dict[str, Any]] = []
    for msg in payload:
        if not isinstance(msg, dict):
            continue
        entry: dict[str, Any] = {
            "id": str(msg["id"]),
            "sender_name": str(msg.get("sender_name") or ""),
            "body": truncate_text(msg.get("body"), 600),
            "created_at": str(msg.get("created_at") or ""),
        }
        if customer_id is not None:
            entry["sender_role"] = "customer" if str(msg.get("sender_id", "")) == customer_id else "shop"
        messages.append(entry)
    return messages
