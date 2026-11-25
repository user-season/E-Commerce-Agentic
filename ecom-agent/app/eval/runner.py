"""Automated evaluation runner for ecom-agent (offline contract checks & live evals).

Usage:
    python -m app.eval.runner --mode offline
    python -m app.eval.runner --mode live --base-url http://localhost:8002/api/v1 --token <JWT>
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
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
    return {
        "mode": "offline",
        "prompt_version": get_settings().PROMPT_VERSION,
        "prompt_chars": len(SYSTEM_PROMPT),
        "registered_tools": sorted(tool_names),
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


async def run_live_eval(
    base_url: str,
    access_token: str,
    dataset_path: Path = DEFAULT_DATASET_PATH,
    *,
    timeout_seconds: float = 95.0,
) -> dict[str, Any]:
    """Execute every multi-turn scenario against a running ecom-agent instance."""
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
                },
                failures=failures,
            ))

    passed_count = sum(1 for item in results if item.passed)
    sorted_lat = sorted(latencies)
    p95_index = max(0, int(len(sorted_lat) * 0.95) - 1)
    return {
        "mode": "live",
        "prompt_version": get_settings().PROMPT_VERSION,
        "total_cases": len(results),
        "passed_cases": passed_count,
        "pass_rate": round(passed_count / len(results), 4) if results else 0.0,
        "latency_p50_ms": round(statistics.median(sorted_lat), 1) if sorted_lat else 0.0,
        "latency_p95_ms": round(sorted_lat[p95_index], 1) if sorted_lat else 0.0,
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ecom-agent evaluations")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--base-url", default="http://localhost:8002/api/v1")
    parser.add_argument("--token", default="")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    if args.mode == "offline":
        report = run_offline_audit(args.dataset)
    else:
        if not args.token.strip():
            raise SystemExit("--token is required in live mode")
        report = asyncio.run(run_live_eval(args.base_url, args.token, args.dataset))

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0 if report.get("all_passed", report.get("pass_rate", 0) == 1.0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
