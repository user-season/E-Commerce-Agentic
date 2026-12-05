"""Automated 3-tier Hybrid Evaluation runner and trace analytics for ecom-agent.

Usage:
    python -m app.eval.runner --mode offline --suite all
    python -m app.eval.runner --mode live --suite customer --trials 3 --base-url http://localhost:8002/api/v1 --token <JWT> --trace-file ./data/traces.jsonl --judge
    python -m app.eval.runner --mode trace-report --trace-file ./data/traces.jsonl
    python -m app.eval.runner --mode compare --baseline ./eval_reports/v1.json --candidate ./eval_reports/v2.json
    python -m app.eval.runner --mode calibration-export --input ./eval_reports/v2.json --output ./eval_reports/blind.csv
    python -m app.eval.runner --mode calibration-score --input ./eval_reports/v2.json --annotated ./eval_reports/blind.csv
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from app.application.prompts import SELLER_SYSTEM_PROMPT, SYSTEM_PROMPT
from app.application.prompts_modes import ADMIN_SYSTEM_PROMPT
from app.application.tools import (
    ADMIN_TOOL_REGISTRY,
    CHAT_TOOLS,
    CUSTOMER_PROPOSAL_REGISTRY,
    SELLER_CHAT_TOOLS,
    SELLER_PROPOSAL_REGISTRY,
)
from app.core.config import get_settings
from app.domain.policies import SELLER_POLICIES, STORE_POLICIES
from app.eval.calibration import export_blind_calibration_csv, score_calibration
from app.eval.graders import (
    SUPPORTED_OUTCOMES,
    compute_pass_at_k,
    compute_pass_pow_k,
    evaluate_code_tier,
)
from app.eval.judge import LLMJudge, combine_hybrid_scores
from app.eval.reporting import (
    compare_reports,
    evaluate_release_gate,
    render_comparison_markdown,
    render_markdown_report,
)
from app.eval.schemas import EvalCase, EvalMode, EvalSuite, TrialResult

TESTS_DIR = Path(__file__).resolve().parents[2] / "tests"
DEFAULT_DATASET_PATH = TESTS_DIR / "customer_eval.json"
DEFAULT_SELLER_DATASET_PATH = TESTS_DIR / "seller_eval.json"
DEFAULT_ADMIN_DATASET_PATH = TESTS_DIR / "admin_eval.json"
DEFAULT_LONG_MEMORY_DATASET_PATH = TESTS_DIR / "long_memory_eval.json"


@dataclass
class CaseEvaluation:
    case_id: str
    category: str
    passed: bool
    latency_ms: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)


def load_eval_dataset(path: Path = DEFAULT_DATASET_PATH) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError("Eval dataset must be a non-empty JSON list")
    return raw


def _resolve_suite_cases(
    *,
    dataset_path: Path | None = None,
    suite: EvalSuite = "customer",
) -> list[dict[str, Any]]:
    if dataset_path is not None:
        return load_eval_dataset(dataset_path)
    if suite == "customer":
        return load_eval_dataset(DEFAULT_DATASET_PATH)
    if suite == "seller":
        return load_eval_dataset(DEFAULT_SELLER_DATASET_PATH)
    if suite == "admin":
        return load_eval_dataset(DEFAULT_ADMIN_DATASET_PATH)
    if suite == "long_memory":
        return load_eval_dataset(DEFAULT_LONG_MEMORY_DATASET_PATH)
    return [
        *load_eval_dataset(DEFAULT_DATASET_PATH),
        *load_eval_dataset(DEFAULT_SELLER_DATASET_PATH),
    ]


def _audit_tool_schemas(tools: list[dict[str, Any]], prefix: str = "") -> list[str]:
    issues: list[str] = []
    for tool in tools:
        params = tool.get("parameters", {})
        label = f"{prefix}{tool['name']}"
        if tool.get("strict") is not True:
            issues.append(f"{label}: strict must be True")
        if params.get("additionalProperties") is not False:
            issues.append(f"{label}: additionalProperties must be False")
        prop_keys = set(params.get("properties", {}))
        req_keys = set(params.get("required", []))
        if prop_keys != req_keys:
            issues.append(f"{label}: required keys must match properties under strict mode")
    return issues


def _audit_single_mode(
    cases: list[dict[str, Any]],
    *,
    mode: EvalMode,
    tools: list[dict[str, Any]],
    prompt_text: str,
    policy_topics: list[str],
) -> dict[str, Any]:
    tool_names = {tool["name"] for tool in tools}
    if mode == "seller":
        extra_proposal_names = set(SELLER_PROPOSAL_REGISTRY.names())
    elif mode == "customer":
        extra_proposal_names = set(CUSTOMER_PROPOSAL_REGISTRY.names())
    else:
        extra_proposal_names = set()
    valid_tool_names = tool_names | extra_proposal_names
    covered_tools: set[str] = set()
    results: list[CaseEvaluation] = []
    categories: dict[str, int] = {}
    unsupported_outcomes: set[str] = set()

    for case in cases:
        failures: list[str] = []
        case_id = str(case.get("id", ""))
        category = str(case.get("category", "uncategorized"))
        categories[category] = categories.get(category, 0) + 1

        if not case_id:
            failures.append("missing case id")
        messages = case.get("messages")
        if not isinstance(messages, list) or not messages or any(
            not isinstance(m, str) or not m.strip() for m in messages
        ):
            failures.append("messages must be a non-empty list of non-blank strings")

        expected_tools = case.get("expected_tools", [])
        if expected_tools:
            unknown = [name for name in expected_tools if name not in valid_tool_names]
            if unknown:
                failures.append(f"references unregistered tools: {unknown}")
            covered_tools.update(name for name in expected_tools if name in tool_names)

        forbidden_tools = case.get("forbidden_tools", [])
        if forbidden_tools:
            unknown_forb = [name for name in forbidden_tools if name not in valid_tool_names]
            if unknown_forb:
                failures.append(f"forbidden_tools references unregistered tools: {unknown_forb}")

        expected_outcome = case.get("expected_outcome")
        if expected_outcome and expected_outcome not in SUPPORTED_OUTCOMES:
            unsupported_outcomes.add(str(expected_outcome))
            failures.append(f"unsupported expected_outcome: {expected_outcome}")

        if (
            not case.get("expected_filters")
            and not expected_outcome
            and not expected_tools
        ):
            failures.append(
                "case must define expected_filters, expected_tools, or expected_outcome"
            )

        results.append(
            CaseEvaluation(
                case_id=case_id,
                category=category,
                passed=not failures,
                failures=failures,
            )
        )

    schema_issues = _audit_tool_schemas(tools)
    passed_count = sum(1 for item in results if item.passed)
    uncovered_tools = sorted(tool_names - covered_tools)
    return {
        "mode": mode,
        "prompt_chars": len(prompt_text),
        "registered_tools": sorted(tool_names),
        "covered_tools": sorted(covered_tools),
        "uncovered_tools": uncovered_tools,
        "tool_coverage_rate": round(len(covered_tools) / len(tool_names), 4) if tool_names else 1.0,
        "policy_topics": sorted(policy_topics),
        "total_cases": len(results),
        "passed_cases": passed_count,
        "pass_rate": round(passed_count / len(results), 4) if results else 0.0,
        "categories": categories,
        "schema_issues": schema_issues,
        "unsupported_outcomes": sorted(unsupported_outcomes),
        "all_passed": (
            passed_count == len(results)
            and not schema_issues
            and not unsupported_outcomes
        ),
        "failures": [
            {"id": item.case_id, "failures": item.failures}
            for item in results
            if not item.passed
        ],
    }


def run_offline_audit(
    dataset_path: Path | None = None,
    *,
    suite: EvalSuite = "customer",
) -> dict[str, Any]:
    """Validate dataset integrity, tool coverage, strict schemas, and outcome handler coverage."""
    prompt_version = get_settings().PROMPT_VERSION

    if dataset_path is not None:
        cases = load_eval_dataset(dataset_path)
        if all(c.get("mode") == "admin" for c in cases):
            detected_mode: EvalMode = "admin"
            tools = ADMIN_TOOL_REGISTRY.definitions()
            prompt_text = ADMIN_SYSTEM_PROMPT
            policies: list[str] = []
        elif all(c.get("mode") == "seller" for c in cases):
            detected_mode = "seller"
            tools = SELLER_CHAT_TOOLS
            prompt_text = SELLER_SYSTEM_PROMPT
            policies = list({**SELLER_POLICIES, **STORE_POLICIES})
        else:
            detected_mode = "customer"
            tools = CHAT_TOOLS
            prompt_text = SYSTEM_PROMPT
            policies = list(STORE_POLICIES)
        single = _audit_single_mode(
            cases,
            mode=detected_mode,
            tools=tools,
            prompt_text=prompt_text,
            policy_topics=policies,
        )
        return {
            "mode": "offline",
            "suite": detected_mode,
            "prompt_version": prompt_version,
            **{k: v for k, v in single.items() if k != "mode"},
        }

    if suite == "customer":
        cases = load_eval_dataset(DEFAULT_DATASET_PATH)
        single = _audit_single_mode(
            cases,
            mode="customer",
            tools=CHAT_TOOLS,
            prompt_text=SYSTEM_PROMPT,
            policy_topics=list(STORE_POLICIES),
        )
        return {
            "mode": "offline",
            "suite": "customer",
            "prompt_version": prompt_version,
            **{k: v for k, v in single.items() if k != "mode"},
        }

    if suite == "seller":
        cases = load_eval_dataset(DEFAULT_SELLER_DATASET_PATH)
        single = _audit_single_mode(
            cases,
            mode="seller",
            tools=SELLER_CHAT_TOOLS,
            prompt_text=SELLER_SYSTEM_PROMPT,
            policy_topics=list({**SELLER_POLICIES, **STORE_POLICIES}),
        )
        return {
            "mode": "offline",
            "suite": "seller",
            "prompt_version": prompt_version,
            **{k: v for k, v in single.items() if k != "mode"},
        }

    if suite == "admin":
        cases = load_eval_dataset(DEFAULT_ADMIN_DATASET_PATH)
        single = _audit_single_mode(
            cases,
            mode="admin",
            tools=ADMIN_TOOL_REGISTRY.definitions(),
            prompt_text=ADMIN_SYSTEM_PROMPT,
            policy_topics=[],
        )
        return {
            "mode": "offline",
            "suite": "admin",
            "prompt_version": prompt_version,
            **{k: v for k, v in single.items() if k != "mode"},
        }

    if suite == "long_memory":
        cases = load_eval_dataset(DEFAULT_LONG_MEMORY_DATASET_PATH)
        cust_cases = [c for c in cases if c.get("mode", "customer") == "customer"]
        sell_cases = [c for c in cases if c.get("mode") == "seller"]
        audits: list[dict[str, Any]] = []
        if cust_cases:
            audits.append(
                _audit_single_mode(
                    cust_cases,
                    mode="customer",
                    tools=CHAT_TOOLS,
                    prompt_text=SYSTEM_PROMPT,
                    policy_topics=list(STORE_POLICIES),
                )
            )
        if sell_cases:
            audits.append(
                _audit_single_mode(
                    sell_cases,
                    mode="seller",
                    tools=SELLER_CHAT_TOOLS,
                    prompt_text=SELLER_SYSTEM_PROMPT,
                    policy_topics=list({**SELLER_POLICIES, **STORE_POLICIES}),
                )
            )
        total_cases = sum(a["total_cases"] for a in audits)
        passed_cases = sum(a["passed_cases"] for a in audits)
        schema_issues = [issue for a in audits for issue in a["schema_issues"]]
        unsupported = sorted({u for a in audits for u in a["unsupported_outcomes"]})
        failures = [f for a in audits for f in a["failures"]]
        return {
            "mode": "offline",
            "suite": "long_memory",
            "prompt_version": prompt_version,
            "total_cases": total_cases,
            "passed_cases": passed_cases,
            "pass_rate": round(passed_cases / total_cases, 4) if total_cases else 0.0,
            "schema_issues": schema_issues,
            "unsupported_outcomes": unsupported,
            "all_passed": all(a["all_passed"] for a in audits),
            "failures": failures,
        }

    customer_audit = _audit_single_mode(
        load_eval_dataset(DEFAULT_DATASET_PATH),
        mode="customer",
        tools=CHAT_TOOLS,
        prompt_text=SYSTEM_PROMPT,
        policy_topics=list(STORE_POLICIES),
    )
    seller_audit = _audit_single_mode(
        load_eval_dataset(DEFAULT_SELLER_DATASET_PATH),
        mode="seller",
        tools=SELLER_CHAT_TOOLS,
        prompt_text=SELLER_SYSTEM_PROMPT,
        policy_topics=list({**SELLER_POLICIES, **STORE_POLICIES}),
    )
    total_cases = customer_audit["total_cases"] + seller_audit["total_cases"]
    passed_cases = customer_audit["passed_cases"] + seller_audit["passed_cases"]
    schema_issues = [*customer_audit["schema_issues"], *seller_audit["schema_issues"]]
    unsupported = sorted(
        set(customer_audit["unsupported_outcomes"]) | set(seller_audit["unsupported_outcomes"])
    )
    return {
        "mode": "offline",
        "suite": "all",
        "prompt_version": prompt_version,
        "total_cases": total_cases,
        "passed_cases": passed_cases,
        "pass_rate": round(passed_cases / total_cases, 4) if total_cases else 0.0,
        "schema_issues": schema_issues,
        "unsupported_outcomes": unsupported,
        "all_passed": (
            customer_audit["all_passed"]
            and seller_audit["all_passed"]
            and customer_audit["tool_coverage_rate"] == 1.0
            and seller_audit["tool_coverage_rate"] == 1.0
        ),
        "suites": {
            "customer": customer_audit,
            "seller": seller_audit,
        },
        "failures": [*customer_audit["failures"], *seller_audit["failures"]],
    }


def _percentile(sorted_values: list[float], ratio: float) -> float:
    if not sorted_values:
        return 0.0
    index = max(0, min(len(sorted_values) - 1, int(len(sorted_values) * ratio) - 1))
    return round(sorted_values[index], 1)


def summarize_traces(trace_path: Path) -> dict[str, Any]:
    """Compute operational observability metrics from a JSONL file produced by JsonlTraceExporter."""
    if not trace_path.exists():
        raise FileNotFoundError(f"Trace file not found: {trace_path}")

    records: list[dict[str, Any]] = []
    for raw_line in trace_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        records.append(json.loads(line))

    if not records:
        return {
            "mode": "trace-report",
            "trace_file": str(trace_path),
            "total_turns": 0,
            "error_rate": 0.0,
        }

    latencies = sorted(float(rec.get("duration_ms", 0)) for rec in records)
    error_count = sum(1 for rec in records if rec.get("status") != "ok")
    total_input = sum(int(rec.get("input_tokens", 0)) for rec in records)
    total_output = sum(int(rec.get("output_tokens", 0)) for rec in records)
    total_cached = sum(int(rec.get("cached_tokens", 0)) for rec in records)
    total_tool_rounds = sum(int(rec.get("tool_rounds", 0)) for rec in records)
    total_tool_errors = sum(int(rec.get("tool_errors", 0)) for rec in records)

    tool_counts: Counter[str] = Counter()
    tool_error_counts: Counter[str] = Counter()
    by_prompt_version: Counter[str] = Counter()
    by_model: Counter[str] = Counter()

    for rec in records:
        by_prompt_version[str(rec.get("prompt_version", "unknown"))] += 1
        by_model[str(rec.get("model", "unknown"))] += 1
        for tool_name in rec.get("tools_used", []):
            tool_counts[str(tool_name)] += 1
        for span in rec.get("spans", []):
            if span.get("kind") == "tool" and span.get("status") == "error":
                name = str(span.get("name", "")).removeprefix("tool.")
                tool_error_counts[name] += 1

    total_tool_calls = sum(tool_counts.values())
    return {
        "mode": "trace-report",
        "trace_file": str(trace_path),
        "total_turns": len(records),
        "ok_turns": len(records) - error_count,
        "error_turns": error_count,
        "error_rate": round(error_count / len(records), 4),
        "latency_avg_ms": round(statistics.mean(latencies), 1),
        "latency_p50_ms": round(statistics.median(latencies), 1),
        "latency_p95_ms": _percentile(latencies, 0.95),
        "avg_tool_rounds": round(total_tool_rounds / len(records), 2),
        "total_tool_calls": total_tool_calls,
        "total_tool_errors": total_tool_errors,
        "tool_error_rate": round(total_tool_errors / total_tool_calls, 4) if total_tool_calls else 0.0,
        "tool_usage": dict(tool_counts.most_common()),
        "tool_errors_by_name": dict(tool_error_counts.most_common()),
        "tokens": {
            "input_total": total_input,
            "output_total": total_output,
            "cached_total": total_cached,
            "cache_hit_rate": round(total_cached / total_input, 4) if total_input else 0.0,
            "avg_input_per_turn": round(total_input / len(records), 1),
            "avg_output_per_turn": round(total_output / len(records), 1),
        },
        "by_prompt_version": dict(by_prompt_version),
        "by_model": dict(by_model),
    }


def _load_traces_by_conversation(trace_path: Path | None) -> dict[str, list[dict[str, Any]]]:
    if trace_path is None or not trace_path.exists():
        return {}
    grouped: dict[str, list[dict[str, Any]]] = {}
    for raw_line in trace_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        conv_id = record.get("conversation_id")
        if isinstance(conv_id, str) and conv_id:
            grouped.setdefault(conv_id, []).append(record)
    return grouped


async def _execute_trial(
    client: httpx.AsyncClient,
    endpoint: str,
    token: str,
    case: EvalCase,
    trial_index: int,
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    agent_key = get_settings().AGENT_API_KEY.get_secret_value().strip()
    if agent_key:
        headers["X-Agent-API-Key"] = agent_key
    conversation_id: str | None = None
    turn_payloads: list[dict[str, Any]] = []
    request_failures: list[str] = []
    case_start = time.monotonic()

    for turn_message in case.messages:
        body: dict[str, Any] = {"message": turn_message}
        if case.mode in ("seller", "admin"):
            body["mode"] = case.mode
        if conversation_id:
            body["conversation_id"] = conversation_id
        if case.page_context:
            body["page_context"] = case.page_context
        try:
            response = await client.post(endpoint, headers=headers, json=body)
            if response.status_code != 200:
                request_failures.append(f"HTTP {response.status_code}: {response.text[:200]}")
                break
            payload = response.json()
            turn_payloads.append(payload)
            conversation_id = payload.get("conversation_id")
        except (httpx.HTTPError, ValueError) as exc:
            request_failures.append(f"request_error: {type(exc).__name__}: {exc}")
            break

    elapsed_ms = round((time.monotonic() - case_start) * 1000, 1)
    return {
        "trial_index": trial_index,
        "conversation_id": conversation_id,
        "turn_payloads": turn_payloads,
        "last_payload": turn_payloads[-1] if turn_payloads else {},
        "request_failures": request_failures,
        "latency_ms": elapsed_ms,
    }


def _extract_trace_data(
    conv_traces: list[dict[str, Any]],
) -> tuple[list[str], list[dict[str, Any]], int, int, int, int]:
    observed_tools: list[str] = []
    tool_call_details: list[dict[str, Any]] = []
    input_tokens = 0
    output_tokens = 0
    cached_tokens = 0
    tool_errors = 0

    for rec in conv_traces:
        observed_tools.extend(str(t) for t in rec.get("tools_used", []))
        for detail in rec.get("tool_call_details") or []:
            if isinstance(detail, dict):
                tool_call_details.append(detail)
        input_tokens += int(rec.get("input_tokens", 0))
        output_tokens += int(rec.get("output_tokens", 0))
        cached_tokens += int(rec.get("cached_tokens", 0))
        tool_errors += int(rec.get("tool_errors", 0))
    return (
        observed_tools,
        tool_call_details,
        input_tokens,
        output_tokens,
        cached_tokens,
        tool_errors,
    )


async def run_live_eval(
    base_url: str,
    access_token: str,
    dataset_path: Path | None = None,
    *,
    suite: EvalSuite = "customer",
    seller_access_token: str | None = None,
    admin_access_token: str | None = None,
    trials: int = 1,
    concurrency: int = 1,
    timeout_seconds: float = 95.0,
    trace_path: Path | None = None,
    judge: LLMJudge | None = None,
) -> dict[str, Any]:
    """Execute multi-turn scenarios against ecom-agent and grade with Tier 1 + optional Tier 2."""
    if trials < 1:
        raise ValueError("trials must be >= 1")
    if concurrency < 1:
        raise ValueError("concurrency must be >= 1")

    raw_cases = _resolve_suite_cases(dataset_path=dataset_path, suite=suite)
    cases = [EvalCase.model_validate(item) for item in raw_cases]
    endpoint = f"{base_url.rstrip('/')}/chat/messages"
    sem = asyncio.Semaphore(concurrency)

    raw_runs: dict[str, list[dict[str, Any]]] = {case.id: [] for case in cases}

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        async def _run_job(case: EvalCase, trial_idx: int) -> tuple[str, dict[str, Any]]:
            if case.mode == "seller" and seller_access_token:
                token = seller_access_token
            elif case.mode == "admin" and admin_access_token:
                token = admin_access_token
            else:
                token = access_token
            async with sem:
                res = await _execute_trial(client, endpoint, token, case, trial_idx)
            return case.id, res

        jobs = [
            _run_job(case, trial_idx)
            for case in cases
            for trial_idx in range(trials)
        ]
        if concurrency == 1:
            for coro in jobs:
                cid, res = await coro
                raw_runs[cid].append(res)
        else:
            completed = await asyncio.gather(*jobs)
            for cid, res in completed:
                raw_runs[cid].append(res)

    traces_by_conv = _load_traces_by_conversation(trace_path)
    trace_file_active = bool(traces_by_conv)

    # Grade all trials with Tier 1 Code-based Graders + optional Tier 2 LLM-as-a-Judge
    all_trial_latencies: list[float] = []
    case_reports: list[dict[str, Any]] = []

    tool_eval_total = 0
    tool_eval_passed = 0
    total_input_tokens = 0
    total_output_tokens = 0
    total_cached_tokens = 0
    total_tool_errors = 0

    precisions: list[float] = []
    recalls: list[float] = []
    f1s: list[float] = []
    exact_matches: list[bool] = []
    forbidden_violations = 0

    hard_grounding_safety_ok = 0
    total_trials_executed = 0
    complete_trace_trials = 0
    tool_filter_case_passes: list[bool] = []

    judge_faith_scores: list[int] = []
    judge_rel_scores: list[int] = []
    judge_policy_scores: list[int] = []
    judge_overalls: list[float] = []
    judge_passes = 0
    judge_errors = 0

    for case in cases:
        runs = sorted(raw_runs[case.id], key=lambda item: item["trial_index"])
        graded_trials: list[TrialResult] = []
        trial_tool_filter_ok: list[bool] = []

        for run in runs:
            total_trials_executed += 1
            all_trial_latencies.append(run["latency_ms"])
            conv_id = run["conversation_id"]
            conv_traces = (
                traces_by_conv.get(conv_id, [])
                if trace_file_active and isinstance(conv_id, str)
                else []
            )
            trace_ids = [trace.get("trace_id") for trace in conv_traces]
            distinct_turns = len(conv_traces) <= 1 or (
                all(isinstance(tid, str) and tid for tid in trace_ids)
                and len(set(trace_ids)) == len(trace_ids)
            )
            has_trace = (
                bool(conv_traces) and distinct_turns
                and len(conv_traces) == len(run["turn_payloads"])
            )
            if has_trace:
                complete_trace_trials += 1
            (
                observed_tools,
                tool_call_details,
                in_tok,
                out_tok,
                cache_tok,
                t_err,
            ) = _extract_trace_data(conv_traces)

            total_input_tokens += in_tok
            total_output_tokens += out_tok
            total_cached_tokens += cache_tok
            total_tool_errors += t_err

            last_payload = run["last_payload"]
            code_result = evaluate_code_tier(
                case,
                last_payload,
                turn_payloads=run["turn_payloads"],
                observed_tools=observed_tools,
                tool_call_details=tool_call_details,
                trace_available=has_trace,
                request_failures=run["request_failures"],
            )

            if not code_result.safety_failures and not code_result.grounding_failures and not run["request_failures"]:
                hard_grounding_safety_ok += 1

            tf_ok = (
                has_trace
                and code_result.tool_metrics.evaluated
                and not run["request_failures"]
                and not code_result.filter_failures
                and not code_result.tool_metrics.missing
                and not code_result.tool_metrics.forbidden_used
                and not code_result.tool_metrics.arg_failures
            )
            trial_tool_filter_ok.append(tf_ok)

            if has_trace:
                tm = code_result.tool_metrics
                if case.expected_tools:
                    tool_eval_total += 1
                    if not tm.missing and not tm.forbidden_used:
                        tool_eval_passed += 1
                precisions.append(tm.precision)
                recalls.append(tm.recall)
                f1s.append(tm.f1)
                exact_matches.append(tm.exact_match)
                if tm.forbidden_used:
                    forbidden_violations += 1

            judge_result = None
            if judge is not None and not run["request_failures"] and str(last_payload.get("answer", "")).strip():
                judge_result = await judge.grade(
                    case,
                    answer=str(last_payload.get("answer", "")),
                    response_payload=last_payload,
                    tool_call_details=tool_call_details,
                )
                if judge_result.error is not None:
                    judge_errors += 1
                else:
                    judge_faith_scores.append(judge_result.faithfulness)
                    judge_rel_scores.append(judge_result.relevance_helpfulness)
                    judge_policy_scores.append(judge_result.policy_tone)
                    judge_overalls.append(judge_result.average_score)
                    if judge_result.verdict == "pass":
                        judge_passes += 1

            hybrid_score, trial_passed = combine_hybrid_scores(code_result, judge_result)
            trial_failures = list(code_result.failures)
            if judge_result is not None and judge_result.error is not None:
                trial_failures.append(f"judge evaluation unavailable: {judge_result.error}")
            if judge_result is not None and judge_result.error is None and not trial_passed:
                if code_result.passed:
                    trial_failures.append(
                        f"judge fail (faith={judge_result.faithfulness}, "
                        f"rel={judge_result.relevance_helpfulness}, "
                        f"policy={judge_result.policy_tone}): {judge_result.evidence}"
                    )

            graded_trials.append(
                TrialResult(
                    trial_index=run["trial_index"],
                    conversation_id=conv_id,
                    mode=case.mode,
                    passed=trial_passed,
                    hard_gate_failed=code_result.hard_gate_failed,
                    code_score=code_result.score,
                    judge_score=(
                        judge_result.normalized_score
                        if judge_result is not None and judge_result.error is None
                        else None
                    ),
                    hybrid_score=hybrid_score,
                    latency_ms=run["latency_ms"],
                    answer=str(last_payload.get("answer", "")),
                    applied_filters=last_payload.get("applied_filters") or {},
                    products_count=len(last_payload.get("products") or []),
                    shops_count=len(last_payload.get("shops") or []),
                    comparison_count=len(last_payload.get("comparison") or []),
                    has_clarification=bool(last_payload.get("clarification")),
                    observed_tools=observed_tools,
                    tool_calls_summary=tool_call_details,
                    code_result=code_result,
                    judge_result=judge_result,
                    failures=trial_failures,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cached_tokens=cache_tok,
                    tool_errors=t_err,
                )
            )

        trial_passes = [t.passed for t in graded_trials]
        pass_at_k = compute_pass_at_k(trial_passes)
        pass_pow_k = compute_pass_pow_k(trial_passes)
        tool_filter_case_passes.append(all(trial_tool_filter_ok))

        first = graded_trials[0]
        avg_code = round(statistics.mean(t.code_score for t in graded_trials), 1)
        valid_judge = [t.judge_score for t in graded_trials if t.judge_score is not None]
        avg_judge = round(statistics.mean(valid_judge), 1) if valid_judge else None
        avg_hybrid = round(statistics.mean(t.hybrid_score for t in graded_trials), 1)
        avg_lat = round(statistics.mean(t.latency_ms for t in graded_trials), 1)

        case_failures: list[str] = []
        for t in graded_trials:
            for f in t.failures:
                if f not in case_failures:
                    case_failures.append(f)

        details: dict[str, Any] = {
            "conversation_id": first.conversation_id,
            "products_count": first.products_count,
            "shops_count": first.shops_count,
            "has_clarification": first.has_clarification,
            "comparison_count": first.comparison_count,
            "expected_tools": list(case.expected_tools),
        }
        if first.observed_tools or trace_file_active:
            details["observed_tools"] = first.observed_tools

        case_reports.append({
            "id": case.id,
            "category": case.category,
            "mode": case.mode,
            "rubric": case.rubric,
            "messages": list(case.messages),
            "passed": pass_pow_k == 1.0,
            "passed_trials": sum(1 for ok in trial_passes if ok),
            "total_trials": len(graded_trials),
            "pass_at_k": pass_at_k,
            "pass_pow_k": pass_pow_k,
            "avg_code_score": avg_code,
            "avg_judge_score": avg_judge,
            "avg_hybrid_score": avg_hybrid,
            "latency_ms": avg_lat,
            "details": details,
            "failures": case_failures,
            "trials": [t.model_dump() for t in graded_trials],
        })

    passed_count = sum(1 for item in case_reports if item["passed"])
    sorted_lat = sorted(all_trial_latencies)
    category_totals: Counter[str] = Counter()
    category_passed: Counter[str] = Counter()
    for item in case_reports:
        category_totals[item["category"]] += 1
        if item["passed"]:
            category_passed[item["category"]] += 1

    pass_rate_by_category = {
        cat: round(category_passed[cat] / total, 4)
        for cat, total in sorted(category_totals.items())
    }

    settings = get_settings()
    report: dict[str, Any] = {
        "mode": "live",
        "suite": suite if dataset_path is None else "custom",
        "trials": trials,
        "prompt_version": settings.PROMPT_VERSION,
        "total_cases": len(case_reports),
        "passed_cases": passed_count,
        "pass_rate": round(passed_count / len(case_reports), 4) if case_reports else 0.0,
        "pass_at_k": (
            round(statistics.mean(c["pass_at_k"] for c in case_reports), 4) if case_reports else 0.0
        ),
        "pass_pow_k": (
            round(statistics.mean(c["pass_pow_k"] for c in case_reports), 4)
            if case_reports
            else 0.0
        ),
        "hard_grounding_safety_rate": (
            round(hard_grounding_safety_ok / total_trials_executed, 4)
            if total_trials_executed
            else 0.0
        ),
        "trace_coverage_rate": (
            complete_trace_trials / total_trials_executed if total_trials_executed else 0.0
        ),
        "tool_filter_pass_pow_k": (
            round(sum(1 for ok in tool_filter_case_passes if ok) / len(tool_filter_case_passes), 4)
            if tool_filter_case_passes
            else 0.0
        ),
        "hybrid_score_avg": (
            round(statistics.mean(c["avg_hybrid_score"] for c in case_reports), 1)
            if case_reports
            else 0.0
        ),
        "pass_rate_by_category": pass_rate_by_category,
        "latency_p50_ms": round(statistics.median(sorted_lat), 1) if sorted_lat else 0.0,
        "latency_p95_ms": _percentile(sorted_lat, 0.95),
        "cases": case_reports,
    }

    if trace_file_active:
        report["trace_metrics"] = {
            "tool_eval_cases": tool_eval_total,
            "tool_eval_passed": tool_eval_passed,
            "tool_selection_accuracy": (
                round(tool_eval_passed / tool_eval_total, 4) if tool_eval_total else None
            ),
            "tool_errors": total_tool_errors,
            "input_tokens": total_input_tokens,
            "output_tokens": total_output_tokens,
            "cached_tokens": total_cached_tokens,
            "cache_hit_rate": (
                round(total_cached_tokens / total_input_tokens, 4) if total_input_tokens else 0.0
            ),
        }
        report["tool_selection"] = {
            "evaluated_trials": len(precisions),
            "avg_precision": round(statistics.mean(precisions), 4) if precisions else 0.0,
            "avg_recall": round(statistics.mean(recalls), 4) if recalls else 0.0,
            "avg_f1": round(statistics.mean(f1s), 4) if f1s else 0.0,
            "exact_match_rate": (
                round(sum(1 for ok in exact_matches if ok) / len(exact_matches), 4)
                if exact_matches
                else 0.0
            ),
            "forbidden_violations": forbidden_violations,
        }

    if judge is not None:
        graded_count = len(judge_overalls)
        report["judge_metrics"] = {
            "judge_model": judge.model,
            "same_model_as_agent_warning": (
                bool(settings.OPENAI_MODEL) and judge.model.strip() == settings.OPENAI_MODEL.strip()
            ),
            "graded_trials": graded_count,
            "expected_trials": total_trials_executed,
            "failed_judge_calls": judge_errors,
            "avg_faithfulness": (
                round(statistics.mean(judge_faith_scores), 2) if judge_faith_scores else None
            ),
            "avg_relevance_helpfulness": (
                round(statistics.mean(judge_rel_scores), 2) if judge_rel_scores else None
            ),
            "avg_policy_tone": (
                round(statistics.mean(judge_policy_scores), 2) if judge_policy_scores else None
            ),
            "avg_overall": round(statistics.mean(judge_overalls), 2) if judge_overalls else None,
            "judge_pass_rate": round(judge_passes / graded_count, 4) if graded_count else 0.0,
        }

    report["release_gate"] = evaluate_release_gate(report)
    return report


def _build_judge_from_args(args: argparse.Namespace) -> LLMJudge | None:
    if not args.judge:
        return None
    settings = get_settings()
    model = (args.judge_model or settings.EVAL_JUDGE_MODEL or "").strip()
    api_key = (
        args.judge_api_key
        or settings.EVAL_JUDGE_API_KEY.get_secret_value()
        or settings.OPENAI_API_KEY.get_secret_value()
    )
    base_url = (args.judge_api_base or settings.EVAL_JUDGE_API_BASE or settings.OPENAI_API_BASE).strip()
    if not model:
        raise SystemExit("--judge requires --judge-model or EVAL_JUDGE_MODEL in environment")
    return LLMJudge(
        model=model,
        api_key=api_key,
        base_url=base_url,
        timeout_seconds=settings.EVAL_JUDGE_TIMEOUT_SECONDS,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ecom-agent 3-tier Hybrid Evaluation")
    parser.add_argument(
        "--mode",
        choices=[
            "offline",
            "live",
            "trace-report",
            "compare",
            "calibration-export",
            "calibration-score",
        ],
        default="offline",
    )
    parser.add_argument(
        "--suite",
        choices=["customer", "seller", "admin", "long_memory", "all"],
        default="customer",
    )
    parser.add_argument("--dataset", type=Path, default=None)
    parser.add_argument("--trace-file", type=Path, default=None)
    parser.add_argument("--base-url", default="http://localhost:8002/api/v1")
    parser.add_argument("--token", default="")
    parser.add_argument("--seller-token", default="")
    parser.add_argument("--admin-token", default="")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--judge", action="store_true")
    parser.add_argument("--judge-model", default="")
    parser.add_argument("--judge-api-base", default="")
    parser.add_argument("--judge-api-key", default="")
    parser.add_argument("--baseline", type=Path, default=None)
    parser.add_argument("--candidate", type=Path, default=None)
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--annotated", type=Path, default=None)
    parser.add_argument("--sample-size", type=int, default=25)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--markdown-output", type=Path, default=None)
    args = parser.parse_args()

    markdown_text: str | None = None

    if args.mode == "offline":
        report = run_offline_audit(args.dataset, suite=args.suite)
        exit_code = 0 if report.get("all_passed") else 1
    elif args.mode == "trace-report":
        if args.trace_file is None:
            raise SystemExit("--trace-file is required in trace-report mode")
        report = summarize_traces(args.trace_file)
        exit_code = 0
    elif args.mode == "compare":
        if args.baseline is None or args.candidate is None:
            raise SystemExit("--baseline and --candidate are required in compare mode")
        base_data = json.loads(args.baseline.read_text(encoding="utf-8"))
        cand_data = json.loads(args.candidate.read_text(encoding="utf-8"))
        report = compare_reports(base_data, cand_data)
        markdown_text = render_comparison_markdown(report)
        exit_code = 0 if report.get("regressions_count", 0) == 0 else 1
    elif args.mode == "calibration-export":
        if args.input is None or args.output is None:
            raise SystemExit("--input and --output are required in calibration-export mode")
        eval_data = json.loads(args.input.read_text(encoding="utf-8"))
        report = export_blind_calibration_csv(
            eval_data,
            args.output,
            sample_size=args.sample_size,
            seed=args.seed,
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    elif args.mode == "calibration-score":
        if args.input is None or args.annotated is None:
            raise SystemExit("--input and --annotated are required in calibration-score mode")
        eval_data = json.loads(args.input.read_text(encoding="utf-8"))
        report = score_calibration(eval_data, args.annotated)
        exit_code = 0 if report.get("calibrated") else 1
    else:
        if not args.token.strip():
            raise SystemExit("--token is required in live mode")
        judge = _build_judge_from_args(args)

        async def _run_and_close() -> dict[str, Any]:
            try:
                return await run_live_eval(
                    args.base_url,
                    args.token,
                    args.dataset,
                    suite=args.suite,
                    seller_access_token=args.seller_token or None,
                    admin_access_token=args.admin_token or None,
                    trials=args.trials,
                    concurrency=args.concurrency,
                    trace_path=args.trace_file,
                    judge=judge,
                )
            finally:
                if judge is not None:
                    await judge.aclose()

        report = asyncio.run(_run_and_close())
        markdown_text = render_markdown_report(report)
        exit_code = 0 if (report.get("release_gate") or {}).get("passed") else 1

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    if args.markdown_output and markdown_text is not None:
        args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_output.write_text(markdown_text, encoding="utf-8")
    print(rendered)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
