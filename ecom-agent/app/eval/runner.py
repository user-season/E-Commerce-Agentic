"""Automated evaluation runner and trace analytics for ecom-agent.

Usage:
    python -m app.eval.runner --mode offline
    python -m app.eval.runner --mode live --base-url http://localhost:8002/api/v1 --token <JWT>
    python -m app.eval.runner --mode trace-report --trace-file ./data/traces.jsonl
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

from app.application.chat_service import CHAT_TOOLS, SYSTEM_PROMPT
from app.core.config import get_settings
from app.domain.policies import STORE_POLICIES

DEFAULT_DATASET_PATH = Path(__file__).resolve().parents[2] / "tests" / "customer_eval.json"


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


def run_offline_audit(dataset_path: Path = DEFAULT_DATASET_PATH) -> dict[str, Any]:
    """Validate dataset integrity, tool coverage, strict schemas, and policy coverage."""
    cases = load_eval_dataset(dataset_path)
    tool_names = {tool["name"] for tool in CHAT_TOOLS}
    covered_tools: set[str] = set()
    results: list[CaseEvaluation] = []
    categories: dict[str, int] = {}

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
            unknown = [name for name in expected_tools if name not in tool_names]
            if unknown:
                failures.append(f"references unregistered tools: {unknown}")
            covered_tools.update(name for name in expected_tools if name in tool_names)
        if not case.get("expected_filters") and not case.get("expected_outcome") and not expected_tools:
            failures.append("case must define expected_filters, expected_tools, or expected_outcome")

        results.append(CaseEvaluation(
            case_id=case_id,
            category=category,
            passed=not failures,
            failures=failures,
        ))

    schema_issues: list[str] = []
    for tool in CHAT_TOOLS:
        params = tool.get("parameters", {})
        if tool.get("strict") is not True:
            schema_issues.append(f"{tool['name']}: strict must be True")
        if params.get("additionalProperties") is not False:
            schema_issues.append(f"{tool['name']}: additionalProperties must be False")
        prop_keys = set(params.get("properties", {}))
        req_keys = set(params.get("required", []))
        if prop_keys != req_keys:
            schema_issues.append(f"{tool['name']}: required keys must match properties under strict mode")

    passed_count = sum(1 for item in results if item.passed)
    uncovered_tools = sorted(tool_names - covered_tools)
    return {
        "mode": "offline",
        "prompt_version": get_settings().PROMPT_VERSION,
        "prompt_chars": len(SYSTEM_PROMPT),
        "registered_tools": sorted(tool_names),
        "covered_tools": sorted(covered_tools),
        "uncovered_tools": uncovered_tools,
        "tool_coverage_rate": round(len(covered_tools) / len(tool_names), 4) if tool_names else 1.0,
        "policy_topics": sorted(STORE_POLICIES),
        "total_cases": len(results),
        "passed_cases": passed_count,
        "pass_rate": round(passed_count / len(results), 4),
        "categories": categories,
        "schema_issues": schema_issues,
        "all_passed": passed_count == len(results) and not schema_issues,
        "failures": [
            {"id": item.case_id, "failures": item.failures}
            for item in results
            if not item.passed
        ],
    }


def _check_filters(
    applied: dict[str, Any],
    expected: dict[str, Any] | None,
    forbidden: list[str] | None,
) -> list[str]:
    failures: list[str] = []
    for key, expected_value in (expected or {}).items():
        actual = applied.get(key)
        if isinstance(expected_value, (int, float)) and not isinstance(expected_value, bool):
            try:
                if float(actual) != float(expected_value):
                    failures.append(f"filter {key}: expected {expected_value}, got {actual}")
            except (TypeError, ValueError):
                failures.append(f"filter {key}: expected {expected_value}, got {actual}")
        elif isinstance(expected_value, str):
            if not isinstance(actual, str) or expected_value.lower() not in actual.lower():
                failures.append(f"filter {key}: expected '{expected_value}', got {actual!r}")
        elif actual != expected_value:
            failures.append(f"filter {key}: expected {expected_value!r}, got {actual!r}")
    for key in (forbidden or []):
        if key in applied and applied[key] is not None:
            failures.append(f"forbidden filter {key} was still set to {applied[key]!r}")
    return failures


def _check_expected_outcome(payload: dict[str, Any], expected_outcome: str | None) -> list[str]:
    if not expected_outcome:
        return []
    failures: list[str] = []
    answer = str(payload.get("answer", ""))
    if expected_outcome == "ask_clarification":
        if not payload.get("clarification") and "?" not in answer:
            failures.append("expected clarification prompt or follow-up question")
    elif expected_outcome == "compare_latest_result_ids_in_order":
        if len(payload.get("comparison") or []) < 2:
            failures.append("expected comparison table with at least 2 products")
    elif expected_outcome == "return_verified_shop_cards" and not payload.get("shops"):
        failures.append("expected at least 1 verified shop card")
    return failures


def _percentile(sorted_values: list[float], ratio: float) -> float:
    if not sorted_values:
        return 0.0
    index = max(0, min(len(sorted_values) - 1, int(len(sorted_values) * ratio) - 1))
    return round(sorted_values[index], 1)


def summarize_traces(trace_path: Path) -> dict[str, Any]:
    """Compute Recommender observability metrics from a JSONL file produced by JsonlTraceExporter."""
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


async def run_live_eval(
    base_url: str,
    access_token: str,
    dataset_path: Path = DEFAULT_DATASET_PATH,
    *,
    timeout_seconds: float = 95.0,
    trace_path: Path | None = None,
) -> dict[str, Any]:
    """Execute every multi-turn scenario against a running ecom-agent instance.

    When trace_path points to the agent's JSONL trace log (TRACE_LOG_PATH), also verifies
    expected_tools per case and aggregates tool selection accuracy and token usage.
    """
    cases = load_eval_dataset(dataset_path)
    endpoint = f"{base_url.rstrip('/')}/chat/messages"
    headers = {"Authorization": f"Bearer {access_token}"}
    results: list[CaseEvaluation] = []
    latencies: list[float] = []

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        for case in cases:
            conversation_id: str | None = None
            last_payload: dict[str, Any] = {}
            failures: list[str] = []
            case_start = time.monotonic()

            for turn_message in case["messages"]:
                try:
                    response = await client.post(
                        endpoint,
                        headers=headers,
                        json={
                            "message": turn_message,
                            **({"conversation_id": conversation_id} if conversation_id else {}),
                        },
                    )
                    if response.status_code != 200:
                        failures.append(f"HTTP {response.status_code}: {response.text[:200]}")
                        break
                    last_payload = response.json()
                    conversation_id = last_payload.get("conversation_id")
                except (httpx.HTTPError, ValueError) as exc:
                    failures.append(f"request_error: {type(exc).__name__}: {exc}")
                    break

            elapsed_ms = round((time.monotonic() - case_start) * 1000, 1)
            latencies.append(elapsed_ms)

            if not failures:
                if not str(last_payload.get("answer", "")).strip():
                    failures.append("empty answer")
                applied = last_payload.get("applied_filters") or {}
                failures.extend(_check_filters(
                    applied,
                    case.get("expected_filters"),
                    case.get("forbidden_filters"),
                ))
                failures.extend(_check_expected_outcome(last_payload, case.get("expected_outcome")))

            results.append(CaseEvaluation(
                case_id=case["id"],
                category=case.get("category", "uncategorized"),
                passed=not failures,
                latency_ms=elapsed_ms,
                details={
                    "conversation_id": conversation_id,
                    "products_count": len(last_payload.get("products", [])),
                    "shops_count": len(last_payload.get("shops", [])),
                    "has_clarification": bool(last_payload.get("clarification")),
                    "comparison_count": len(last_payload.get("comparison", [])),
                    "expected_tools": list(case.get("expected_tools", [])),
                },
                failures=failures,
            ))

    traces_by_conv = _load_traces_by_conversation(trace_path)
    tool_eval_total = 0
    tool_eval_passed = 0
    total_input_tokens = 0
    total_output_tokens = 0
    total_cached_tokens = 0
    total_tool_errors = 0

    if traces_by_conv:
        for item in results:
            conv_id = item.details.get("conversation_id")
            conv_traces = traces_by_conv.get(conv_id, []) if isinstance(conv_id, str) else []
            if not conv_traces:
                continue
            observed_tools: list[str] = []
            for rec in conv_traces:
                observed_tools.extend(str(t) for t in rec.get("tools_used", []))
                total_input_tokens += int(rec.get("input_tokens", 0))
                total_output_tokens += int(rec.get("output_tokens", 0))
                total_cached_tokens += int(rec.get("cached_tokens", 0))
                total_tool_errors += int(rec.get("tool_errors", 0))
            item.details["observed_tools"] = observed_tools
            expected_tools = item.details.get("expected_tools") or []
            if expected_tools:
                tool_eval_total += 1
                missing_tools = [t for t in expected_tools if t not in observed_tools]
                if missing_tools:
                    item.failures.append(f"missing expected tools in trace: {missing_tools}")
                    item.passed = False
                else:
                    tool_eval_passed += 1

    passed_count = sum(1 for item in results if item.passed)
    sorted_lat = sorted(latencies)
    category_totals: Counter[str] = Counter()
    category_passed: Counter[str] = Counter()
    for item in results:
        category_totals[item.category] += 1
        if item.passed:
            category_passed[item.category] += 1
    pass_rate_by_category = {
        cat: round(category_passed[cat] / total, 4)
        for cat, total in sorted(category_totals.items())
    }
    report: dict[str, Any] = {
        "mode": "live",
        "prompt_version": get_settings().PROMPT_VERSION,
        "total_cases": len(results),
        "passed_cases": passed_count,
        "pass_rate": round(passed_count / len(results), 4) if results else 0.0,
        "pass_rate_by_category": pass_rate_by_category,
        "latency_p50_ms": round(statistics.median(sorted_lat), 1) if sorted_lat else 0.0,
        "latency_p95_ms": _percentile(sorted_lat, 0.95),
        "cases": [
            {
                "id": item.case_id,
                "category": item.category,
                "passed": item.passed,
                "latency_ms": item.latency_ms,
                "details": item.details,
                "failures": item.failures,
            }
            for item in results
        ],
    }
    if traces_by_conv:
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
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ecom-agent evaluations and trace reports")
    parser.add_argument("--mode", choices=["offline", "live", "trace-report"], default="offline")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--trace-file", type=Path, default=None)
    parser.add_argument("--base-url", default="http://localhost:8002/api/v1")
    parser.add_argument("--token", default="")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    if args.mode == "offline":
        report = run_offline_audit(args.dataset)
        exit_code = 0 if report.get("all_passed") else 1
    elif args.mode == "trace-report":
        if args.trace_file is None:
            raise SystemExit("--trace-file is required in trace-report mode")
        report = summarize_traces(args.trace_file)
        exit_code = 0
    else:
        if not args.token.strip():
            raise SystemExit("--token is required in live mode")
        report = asyncio.run(
            run_live_eval(args.base_url, args.token, args.dataset, trace_path=args.trace_file)
        )
        exit_code = 0 if report.get("pass_rate", 0) == 1.0 else 1

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
