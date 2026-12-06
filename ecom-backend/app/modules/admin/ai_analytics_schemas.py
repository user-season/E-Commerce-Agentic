"""Schemas for Admin AI Analytics (metrics-only) and upgraded Audit Logs."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

AiModeFilter = Literal["all", "customer", "seller", "admin"]
AiStatusFilter = Literal["all", "ok", "error"]


class AiModeBreakdown(BaseModel):
    turns: int = 0
    ok_turns: int = 0
    error_turns: int = 0
    active_users: int = 0


class AiDailyPoint(BaseModel):
    date: str
    total_turns: int = 0
    customer_turns: int = 0
    seller_turns: int = 0
    error_turns: int = 0
    avg_latency_ms: float = 0.0
    total_tokens: int = 0


class AiToolUsageItem(BaseModel):
    tool_name: str
    call_count: int


class AiErrorCountItem(BaseModel):
    error_type: str
    count: int


class AiModelPromptItem(BaseModel):
    model: str
    prompt_version: str
    turns: int
    error_turns: int
    avg_latency_ms: float
    total_tokens: int


class AdminAiOverview(BaseModel):
    days: int
    mode: AiModeFilter
    generated_at: datetime
    total_turns: int = 0
    ok_turns: int = 0
    error_turns: int = 0
    error_rate: float = 0.0
    active_users: int = 0
    total_conversations: int = 0
    total_messages: int = 0
    avg_turns_per_conversation: float = 0.0
    latency_avg_ms: float = 0.0
    latency_p50_ms: float = 0.0
    latency_p95_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cache_hit_rate: float = 0.0
    avg_tool_rounds: float = 0.0
    total_tool_calls: int = 0
    total_tool_errors: int = 0
    tool_error_rate: float = 0.0
    feedback_up_count: int = 0
    feedback_down_count: int = 0
    satisfaction_rate: float | None = None
    by_mode: dict[str, AiModeBreakdown] = Field(default_factory=dict)
    daily_series: list[AiDailyPoint] = Field(default_factory=list)
    tool_usage: list[AiToolUsageItem] = Field(default_factory=list)
    errors_by_type: list[AiErrorCountItem] = Field(default_factory=list)
    by_model_prompt: list[AiModelPromptItem] = Field(default_factory=list)


class AdminAiTurnRead(BaseModel):
    id: UUID
    trace_id: str
    mode: Literal["customer", "seller", "admin"]
    status: Literal["ok", "error"]
    error_type: str | None = None
    model: str
    prompt_version: str
    duration_ms: int
    tool_rounds: int
    tools_used: list[str] = Field(default_factory=list)
    tool_errors: int
    input_tokens: int
    output_tokens: int
    cached_tokens: int
    products_returned: int
    shops_returned: int
    user_feedback: Literal["up", "down"] | None = None
    created_at: datetime


class AdminAiTurnPage(BaseModel):
    items: list[AdminAiTurnRead] = Field(default_factory=list)
    page: int
    page_size: int
    total: int
    available_error_types: list[str] = Field(default_factory=list)


class AuditLogItemRead(BaseModel):
    id: UUID
    actor_id: UUID
    actor_email: str | None = None
    actor_name: str | None = None
    action: str
    entity_type: str
    entity_id: UUID
    detail: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AuditLogPage(BaseModel):
    items: list[AuditLogItemRead] = Field(default_factory=list)
    page: int
    page_size: int
    total: int
    available_actions: list[str] = Field(default_factory=list)
    available_entity_types: list[str] = Field(default_factory=list)
