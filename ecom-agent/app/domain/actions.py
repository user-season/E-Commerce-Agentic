"""Domain contracts for Human-in-the-Loop (HITL) assistant actions and turn feedback."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

ActionType = Literal[
    "add_to_cart",
    "toggle_wishlist",
    "follow_shop",
    "cancel_shop_order",
    "advance_shop_order",
    "reply_review",
    "send_conversation_reply",
    "adjust_variant_stock",
]

CUSTOMER_ACTION_TYPES: frozenset[str] = frozenset({
    "add_to_cart",
    "toggle_wishlist",
    "follow_shop",
    "cancel_shop_order",
})

SELLER_ACTION_TYPES: frozenset[str] = frozenset({
    "advance_shop_order",
    "reply_review",
    "send_conversation_reply",
    "adjust_variant_stock",
})


class PendingAction(BaseModel):
    """Structured mutation proposal requiring explicit user confirmation before execution."""

    model_config = ConfigDict(extra="forbid")

    action_id: UUID = Field(default_factory=uuid4)
    action_type: ActionType
    title: str = Field(min_length=2, max_length=160)
    summary: str = Field(min_length=2, max_length=400)
    payload: dict[str, Any] = Field(default_factory=dict)
    requires_confirmation: bool = True


class ActionExecuteRequest(BaseModel):
    """Confirmed HITL action submitted by the authenticated user from ChatWidget."""

    model_config = ConfigDict(extra="forbid")

    action_id: UUID
    action_type: ActionType
    payload: dict[str, Any] = Field(default_factory=dict)


class ActionExecuteResponse(BaseModel):
    """Outcome of executing a confirmed HITL action against ecom-backend."""

    action_id: UUID
    action_type: ActionType
    success: bool
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class TurnFeedbackRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    trace_id: str = Field(min_length=1, max_length=64)
    rating: Literal["up", "down"]
    note: str | None = Field(default=None, max_length=500)


class TurnFeedbackResponse(BaseModel):
    trace_id: str
    rating: Literal["up", "down"]
    note: str | None = None
