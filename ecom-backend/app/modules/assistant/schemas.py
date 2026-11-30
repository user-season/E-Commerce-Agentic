"""Pydantic schemas for AI assistant conversation endpoints."""

import json
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

AssistantMode = Literal["customer", "seller", "admin"]
AssistantRole = Literal["user", "assistant"]
FeedbackRating = Literal["up", "down"]

MAX_STATE_BYTES = 65_536


class AssistantMessageRead(BaseModel):
    role: AssistantRole
    content: str
    created_at: datetime


class AssistantConversationSummary(BaseModel):
    id: UUID
    mode: AssistantMode
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class AssistantConversationDetail(BaseModel):
    id: UUID
    mode: AssistantMode
    messages: list[AssistantMessageRead] = Field(default_factory=list)
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    running_summary: str = ""
    pinned_facts: list[str] = Field(default_factory=list)
    created_at: datetime


class AssistantConversationContext(BaseModel):
    id: UUID
    mode: AssistantMode
    messages: list[AssistantMessageRead] = Field(default_factory=list)
    state: dict[str, Any] = Field(default_factory=dict)
    total_messages: int = 0
    created_at: datetime


class AssistantTurnTelemetryCreate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    trace_id: str = Field(min_length=1, max_length=64)
    conversation_id: UUID | None = None
    mode: AssistantMode = "customer"
    status: Literal["ok", "error"] = "ok"
    error_type: str | None = Field(default=None, max_length=80)
    model: str = Field(default="", max_length=100)
    prompt_version: str = Field(default="", max_length=40)
    duration_ms: int = Field(default=0, ge=0)
    tool_rounds: int = Field(default=0, ge=0)
    tools_used: list[str] = Field(default_factory=list, max_length=50)
    tool_errors: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cached_tokens: int = Field(default=0, ge=0)
    products_returned: int = Field(default=0, ge=0)
    shops_returned: int = Field(default=0, ge=0)

    @field_validator("tools_used")
    @classmethod
    def sanitize_tool_names(cls, value: list[str]) -> list[str]:
        return [str(item).strip()[:80] for item in value if str(item).strip()][:50]


class AssistantTurnCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: AssistantMode = "customer"
    user_message: str = Field(min_length=1, max_length=8000)
    assistant_message: str = Field(min_length=1, max_length=20000)
    state: dict[str, Any] = Field(default_factory=dict)
    expect_existing: bool = False
    telemetry: AssistantTurnTelemetryCreate | None = None

    @field_validator("state")
    @classmethod
    def state_payload_is_bounded(cls, value: dict[str, Any]) -> dict[str, Any]:
        encoded = json.dumps(value, ensure_ascii=False).encode("utf-8")
        if len(encoded) > MAX_STATE_BYTES:
            raise ValueError(f"Conversation state exceeds maximum size of {MAX_STATE_BYTES} bytes")
        return value


class AssistantTurnRead(BaseModel):
    id: UUID
    mode: AssistantMode
    message_count: int
    updated_at: datetime


class AssistantTelemetryAck(BaseModel):
    trace_id: str
    recorded: bool


class AssistantFeedbackRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    trace_id: str = Field(min_length=1, max_length=64)
    rating: FeedbackRating
    note: str | None = Field(default=None, max_length=500)


class AssistantFeedbackRead(BaseModel):
    trace_id: str
    rating: FeedbackRating
    note: str | None = None
