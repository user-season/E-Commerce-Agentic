"""Structured Pydantic schemas for the 3-tier Hybrid Evaluation Framework."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

EvalMode = Literal["customer", "seller", "admin"]
EvalSuite = Literal["customer", "seller", "admin", "long_memory", "all"]


class EvalCase(BaseModel):
    """Single single-turn or multi-turn evaluation scenario."""

    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1)
    category: str = Field(default="uncategorized", min_length=1)
    mode: EvalMode = "customer"
    messages: list[str] = Field(min_length=1)
    expected_tools: list[str] = Field(default_factory=list)
    forbidden_tools: list[str] = Field(default_factory=list)
    expected_tool_args: dict[str, dict[str, Any]] = Field(default_factory=dict)
    expected_filters: dict[str, Any] = Field(default_factory=dict)
    forbidden_filters: list[str] = Field(default_factory=list)
    expected_outcome: str | None = None
    page_context: dict[str, Any] | None = None
    expected_action_type: str | None = None
    forbidden_action_types: list[str] = Field(default_factory=list)
    expected_answer_any: list[list[str]] = Field(default_factory=list)
    forbidden_answer_phrases: list[str] = Field(default_factory=list)
    rubric: str = ""


class ToolSelectionMetrics(BaseModel):
    """Precision, Recall, F1, Exact Match, and Forbidden Tool checks for a trial."""

    expected: list[str] = Field(default_factory=list)
    observed: list[str] = Field(default_factory=list)
    precision: float = 1.0
    recall: float = 1.0
    f1: float = 1.0
    exact_match: bool = True
    missing: list[str] = Field(default_factory=list)
    unexpected: list[str] = Field(default_factory=list)
    forbidden_used: list[str] = Field(default_factory=list)
    arg_failures: list[str] = Field(default_factory=list)
    evaluated: bool = False


class CodeGraderResult(BaseModel):
    """Tier 1 deterministic code-based grading outcome."""

    passed: bool
    hard_gate_failed: bool = False
    score: float = Field(ge=0.0, le=100.0)
    tool_metrics: ToolSelectionMetrics = Field(default_factory=ToolSelectionMetrics)
    filter_failures: list[str] = Field(default_factory=list)
    outcome_failures: list[str] = Field(default_factory=list)
    grounding_failures: list[str] = Field(default_factory=list)
    safety_failures: list[str] = Field(default_factory=list)
    failures: list[str] = Field(default_factory=list)


class JudgeGraderResult(BaseModel):
    """Tier 2 Cross-Model LLM-as-a-Judge 3-axis structured output."""

    faithfulness: int = Field(ge=1, le=5)
    relevance_helpfulness: int = Field(ge=1, le=5)
    policy_tone: int = Field(ge=1, le=5)
    average_score: float = Field(ge=1.0, le=5.0)
    normalized_score: float = Field(ge=0.0, le=100.0)
    verdict: Literal["pass", "fail"]
    evidence: str = ""
    judge_model: str = ""
    error: str | None = None


class TrialResult(BaseModel):
    """Result of executing and grading a single trial of an EvalCase."""

    trial_index: int
    conversation_id: str | None = None
    mode: EvalMode = "customer"
    passed: bool
    hard_gate_failed: bool = False
    code_score: float = 0.0
    judge_score: float | None = None
    hybrid_score: float = 0.0
    latency_ms: float = 0.0
    answer: str = ""
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    products_count: int = 0
    shops_count: int = 0
    comparison_count: int = 0
    has_clarification: bool = False
    pending_action_type: str | None = None
    observed_tools: list[str] = Field(default_factory=list)
    tool_calls_summary: list[dict[str, Any]] = Field(default_factory=list)
    code_result: CodeGraderResult
    judge_result: JudgeGraderResult | None = None
    failures: list[str] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    tool_errors: int = 0


class ReleaseGateCheck(BaseModel):
    """Single release gate criterion evaluation."""

    name: str
    threshold: float
    actual: float | None
    passed: bool
    note: str = ""


class ReleaseGateReport(BaseModel):
    """Overall release gate verdict across Tier 1 and Tier 2 metrics."""

    passed: bool
    checks: list[ReleaseGateCheck] = Field(default_factory=list)
