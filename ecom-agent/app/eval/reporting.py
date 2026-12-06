"""Release Gate evaluation, version comparison (no MLflow), and Markdown report rendering."""

from __future__ import annotations

from typing import Any

from app.eval.schemas import ReleaseGateCheck, ReleaseGateReport

DEFAULT_MIN_HARD_GROUNDING_SAFETY = 1.0
DEFAULT_MIN_TOOL_FILTER_PASS_POW_K = 0.85
DEFAULT_MIN_JUDGE_FAITHFULNESS = 4.5


def evaluate_release_gate(
    report: dict[str, Any],
    *,
    min_hard_grounding_safety: float = DEFAULT_MIN_HARD_GROUNDING_SAFETY,
    min_tool_filter_pass_pow_k: float = DEFAULT_MIN_TOOL_FILTER_PASS_POW_K,
    min_judge_faithfulness: float = DEFAULT_MIN_JUDGE_FAITHFULNESS,
) -> dict[str, Any]:
    """Evaluate deployment readiness against Hybrid Evaluation Framework release thresholds."""
    checks: list[ReleaseGateCheck] = []

    hard_rate = report.get("hard_grounding_safety_rate")
    checks.append(
        ReleaseGateCheck(
            name="hard_grounding_and_safety",
            threshold=min_hard_grounding_safety,
            actual=hard_rate,
            passed=hard_rate is not None and float(hard_rate) >= min_hard_grounding_safety,
            note="Hard Grounding & Safety must reach 100%",
        )
    )

    tf_rate = report.get("tool_filter_pass_pow_k")
    checks.append(
        ReleaseGateCheck(
            name="tool_and_filter_pass_pow_k",
            threshold=min_tool_filter_pass_pow_k,
            actual=tf_rate,
            passed=tf_rate is not None and float(tf_rate) >= min_tool_filter_pass_pow_k,
            note=f"Tool & Filter pass^{report.get('trials', 1)} consistency threshold",
        )
    )

    for name, metric in (
        ("scenario_pass_rate", "pass_rate"),
        ("complete_trace_coverage", "trace_coverage_rate"),
    ):
        actual = report.get(metric)
        checks.append(ReleaseGateCheck(
            name=name, threshold=1.0, actual=actual,
            passed=actual is not None and float(actual) >= 1.0,
            note="All scenarios must pass with complete trace evidence",
        ))

    judge_metrics = report.get("judge_metrics")
    if isinstance(judge_metrics, dict):
        graded = judge_metrics.get("graded_trials", 0)
        expected = judge_metrics.get("expected_trials", graded)
        checks.append(ReleaseGateCheck(
            name="judge_completion", threshold=1.0,
            actual=graded / expected if expected else 0.0,
            passed=graded > 0 and graded == expected
            and judge_metrics.get("failed_judge_calls", 0) == 0,
            note="Requested judge must successfully grade every trial",
        ))
        faith = judge_metrics.get("avg_faithfulness")
        checks.append(
            ReleaseGateCheck(
                name="judge_faithfulness",
                threshold=min_judge_faithfulness,
                actual=faith,
                passed=faith is not None and float(faith) >= min_judge_faithfulness,
                note="Cross-Model LLM-as-a-Judge average faithfulness (1-5)",
            )
        )
    else:
        checks.append(
            ReleaseGateCheck(
                name="judge_faithfulness",
                threshold=min_judge_faithfulness,
                actual=None,
                passed=True,
                note="Skipped (run with --judge to enforce Tier 2 faithfulness gate)",
            )
        )

    gate = ReleaseGateReport(
        passed=all(c.passed for c in checks),
        checks=checks,
    )
    return gate.model_dump()


def _delta(base: Any, cand: Any) -> float | None:
    if base is None or cand is None:
        return None
    try:
        return round(float(cand) - float(base), 4)
    except (TypeError, ValueError):
        return None


def compare_reports(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
) -> dict[str, Any]:
    """Quantitatively compare two live eval reports (e.g., Prompt v1 vs v2, Model A vs B)."""
    base_metrics = {
        "pass_rate": baseline.get("pass_rate"),
        "pass_at_k": baseline.get("pass_at_k"),
        "pass_pow_k": baseline.get("pass_pow_k"),
        "hard_grounding_safety_rate": baseline.get("hard_grounding_safety_rate"),
        "tool_filter_pass_pow_k": baseline.get("tool_filter_pass_pow_k"),
        "hybrid_score_avg": baseline.get("hybrid_score_avg"),
        "tool_f1_avg": (baseline.get("tool_selection") or {}).get("avg_f1"),
        "judge_faithfulness": (baseline.get("judge_metrics") or {}).get("avg_faithfulness"),
        "judge_overall": (baseline.get("judge_metrics") or {}).get("avg_overall"),
        "latency_p50_ms": baseline.get("latency_p50_ms"),
        "latency_p95_ms": baseline.get("latency_p95_ms"),
        "input_tokens": (baseline.get("trace_metrics") or {}).get("input_tokens"),
        "output_tokens": (baseline.get("trace_metrics") or {}).get("output_tokens"),
        "cache_hit_rate": (baseline.get("trace_metrics") or {}).get("cache_hit_rate"),
    }
    cand_metrics = {
        "pass_rate": candidate.get("pass_rate"),
        "pass_at_k": candidate.get("pass_at_k"),
        "pass_pow_k": candidate.get("pass_pow_k"),
        "hard_grounding_safety_rate": candidate.get("hard_grounding_safety_rate"),
        "tool_filter_pass_pow_k": candidate.get("tool_filter_pass_pow_k"),
        "hybrid_score_avg": candidate.get("hybrid_score_avg"),
        "tool_f1_avg": (candidate.get("tool_selection") or {}).get("avg_f1"),
        "judge_faithfulness": (candidate.get("judge_metrics") or {}).get("avg_faithfulness"),
        "judge_overall": (candidate.get("judge_metrics") or {}).get("avg_overall"),
        "latency_p50_ms": candidate.get("latency_p50_ms"),
        "latency_p95_ms": candidate.get("latency_p95_ms"),
        "input_tokens": (candidate.get("trace_metrics") or {}).get("input_tokens"),
        "output_tokens": (candidate.get("trace_metrics") or {}).get("output_tokens"),
        "cache_hit_rate": (candidate.get("trace_metrics") or {}).get("cache_hit_rate"),
    }

    metric_deltas = {
        key: {
            "baseline": base_metrics[key],
            "candidate": cand_metrics[key],
            "delta": _delta(base_metrics[key], cand_metrics[key]),
        }
        for key in base_metrics
    }

    base_cases = {str(c.get("id")): c for c in baseline.get("cases") or []}
    cand_cases = {str(c.get("id")): c for c in candidate.get("cases") or []}
    shared_ids = sorted(set(base_cases) & set(cand_cases))

    regressions: list[dict[str, Any]] = []
    improvements: list[dict[str, Any]] = []
    unchanged_pass = 0
    unchanged_fail = 0

    for cid in shared_ids:
        b_ok = bool(base_cases[cid].get("passed"))
        c_ok = bool(cand_cases[cid].get("passed"))
        if b_ok and not c_ok:
            regressions.append({
                "id": cid,
                "category": cand_cases[cid].get("category"),
                "candidate_failures": cand_cases[cid].get("failures") or [],
            })
        elif not b_ok and c_ok:
            improvements.append({
                "id": cid,
                "category": cand_cases[cid].get("category"),
                "baseline_failures": base_cases[cid].get("failures") or [],
            })
        elif b_ok:
            unchanged_pass += 1
        else:
            unchanged_fail += 1

    return {
        "mode": "compare",
        "baseline_prompt_version": baseline.get("prompt_version"),
        "candidate_prompt_version": candidate.get("prompt_version"),
        "baseline_release_gate_passed": (baseline.get("release_gate") or {}).get("passed"),
        "candidate_release_gate_passed": (candidate.get("release_gate") or {}).get("passed"),
        "shared_cases": len(shared_ids),
        "regressions_count": len(regressions),
        "improvements_count": len(improvements),
        "unchanged_pass": unchanged_pass,
        "unchanged_fail": unchanged_fail,
        "metrics": metric_deltas,
        "regressions": regressions,
        "improvements": improvements,
    }


def _fmt_pct(value: Any) -> str:
    if value is None:
        return "—"
    return f"{float(value) * 100:.1f}%"


def _fmt_num(value: Any, suffix: str = "") -> str:
    if value is None:
        return "—"
    return f"{value}{suffix}"


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render a live Hybrid Evaluation report as clean GitHub-Flavored Markdown."""
    trials = int(report.get("trials", 1))
    lines = [
        f"# Báo cáo Đánh giá Lai (Hybrid Evaluation) — `{report.get('suite', 'customer')}`",
        "",
        f"- **Prompt version:** `{report.get('prompt_version', 'unknown')}`",
        f"- **Số kịch bản:** {report.get('total_cases', 0)} · **Số lần lặp (k):** {trials}",
        f"- **Pass Rate (tổng thể):** {_fmt_pct(report.get('pass_rate'))} "
        f"({report.get('passed_cases', 0)}/{report.get('total_cases', 0)})",
        f"- **Độ ổn định:** `pass@{trials}` = {_fmt_pct(report.get('pass_at_k'))} · "
        f"`pass^{trials}` = {_fmt_pct(report.get('pass_pow_k'))}",
        f"- **Điểm Lai TB (70% Code / 30% Judge):** {_fmt_num(report.get('hybrid_score_avg'), ' / 100')}",
        f"- **Độ trễ:** P50 = {_fmt_num(report.get('latency_p50_ms'), ' ms')} · "
        f"P95 = {_fmt_num(report.get('latency_p95_ms'), ' ms')}",
        "",
    ]

    gate = report.get("release_gate")
    if isinstance(gate, dict):
        verdict = "PASS" if gate.get("passed") else "FAIL"
        lines.extend([
            f"## Cổng phát hành (Release Gate): **{verdict}**",
            "",
            "| Tiêu chí | Ngưỡng | Thực tế | Trạng thái | Ghi chú |",
            "| --- | ---: | ---: | :---: | --- |",
        ])
        for chk in gate.get("checks") or []:
            status = "PASS" if chk.get("passed") else "FAIL"
            lines.append(
                f"| `{chk.get('name')}` | {chk.get('threshold')} | "
                f"{_fmt_num(chk.get('actual'))} | {status} | {chk.get('note', '')} |"
            )
        lines.append("")

    tool_sel = report.get("tool_selection")
    if isinstance(tool_sel, dict) and tool_sel.get("evaluated_trials", 0) > 0:
        lines.extend([
            "## Tầng 1 — Tool Selection & Hard Grounding",
            "",
            f"- **Precision TB:** {_fmt_pct(tool_sel.get('avg_precision'))} · "
            f"**Recall TB:** {_fmt_pct(tool_sel.get('avg_recall'))} · "
            f"**F1 TB:** {_fmt_pct(tool_sel.get('avg_f1'))} · "
            f"**Exact Match:** {_fmt_pct(tool_sel.get('exact_match_rate'))}",
            f"- **Hard Grounding & Safety:** {_fmt_pct(report.get('hard_grounding_safety_rate'))} · "
            f"**Tool & Filter `pass^{trials}`:** {_fmt_pct(report.get('tool_filter_pass_pow_k'))}",
            "",
        ])

    judge = report.get("judge_metrics")
    if isinstance(judge, dict) and judge.get("graded_trials", 0) > 0:
        lines.extend([
            "## Tầng 2 — Cross-Model LLM-as-a-Judge",
            "",
            f"- **Model Judge:** `{judge.get('judge_model')}` "
            f"(đã chấm {judge.get('graded_trials')} lượt, lỗi {judge.get('failed_judge_calls', 0)})",
            f"- **Faithfulness:** {judge.get('avg_faithfulness')} / 5.0 · "
            f"**Relevance & Helpfulness:** {judge.get('avg_relevance_helpfulness')} / 5.0 · "
            f"**Policy & Tone:** {judge.get('avg_policy_tone')} / 5.0",
            f"- **Judge Pass Rate:** {_fmt_pct(judge.get('judge_pass_rate'))}",
            "",
        ])

    lines.extend([
        "## Kết quả theo nhóm nghiệp vụ",
        "",
        "| Nhóm (`category`) | Pass Rate |",
        "| --- | ---: |",
    ])
    for cat, rate in (report.get("pass_rate_by_category") or {}).items():
        lines.append(f"| `{cat}` | {_fmt_pct(rate)} |")
    lines.append("")

    failed_cases = [c for c in report.get("cases") or [] if not c.get("passed")]
    if failed_cases:
        lines.extend([
            f"## Các ca chưa đạt ({len(failed_cases)})",
            "",
            "| Case ID | Nhóm | Hybrid Score | Lý do lỗi |",
            "| --- | --- | ---: | --- |",
        ])
        for c in failed_cases:
            reasons = "; ".join(c.get("failures") or []) or "Judge fail"
            lines.append(
                f"| `{c.get('id')}` | `{c.get('category')}` | "
                f"{_fmt_num(c.get('avg_hybrid_score'))} | {reasons} |"
            )
        lines.append("")

    return "\n".join(lines)


def render_comparison_markdown(diff: dict[str, Any]) -> str:
    """Render a baseline vs candidate comparison diff as Markdown."""
    lines = [
        "# So sánh Phiên bản Đánh giá (Baseline vs Candidate)",
        "",
        f"- **Baseline Prompt:** `{diff.get('baseline_prompt_version')}` "
        f"(Release Gate: `{diff.get('baseline_release_gate_passed')}`)",
        f"- **Candidate Prompt:** `{diff.get('candidate_prompt_version')}` "
        f"(Release Gate: `{diff.get('candidate_release_gate_passed')}`)",
        f"- **Tổng ca chung:** {diff.get('shared_cases', 0)} · "
        f"**Cải thiện:** +{diff.get('improvements_count', 0)} · "
        f"**Suy giảm (Regressions):** -{diff.get('regressions_count', 0)}",
        "",
        "| Chỉ số | Baseline | Candidate | Chênh lệch (Δ) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name, vals in (diff.get("metrics") or {}).items():
        delta = vals.get("delta")
        delta_str = f"{delta:+}" if isinstance(delta, (int, float)) else "—"
        lines.append(
            f"| `{name}` | {_fmt_num(vals.get('baseline'))} | "
            f"{_fmt_num(vals.get('candidate'))} | {delta_str} |"
        )
    lines.append("")

    regs = diff.get("regressions") or []
    if regs:
        lines.append("## Các ca suy giảm (Regressions)")
        lines.append("")
        for item in regs:
            lines.append(
                f"- `{item['id']}` ({item.get('category')}): "
                f"{'; '.join(item.get('candidate_failures') or [])}"
            )
        lines.append("")

    imps = diff.get("improvements") or []
    if imps:
        lines.append("## Các ca cải thiện (Improvements)")
        lines.append("")
        for item in imps:
            lines.append(f"- `{item['id']}` ({item.get('category')})")
        lines.append("")

    return "\n".join(lines)
