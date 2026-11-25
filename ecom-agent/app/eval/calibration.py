"""Tier 3 Human Calibration (blind CSV export + Cohen's Kappa agreement scoring)."""

from __future__ import annotations

import csv
import json
import random
from collections import Counter
from pathlib import Path
from typing import Any


def cohens_kappa(labels_a: list[int], labels_b: list[int]) -> float:
    """Compute unweighted Cohen's Kappa between two discrete label sequences."""
    if len(labels_a) != len(labels_b):
        raise ValueError("Label sequences must have identical length")
    n = len(labels_a)
    if n == 0:
        return 0.0

    observed_agreement = sum(1 for a, b in zip(labels_a, labels_b) if a == b) / n
    counts_a = Counter(labels_a)
    counts_b = Counter(labels_b)
    categories = set(counts_a) | set(counts_b)
    expected_agreement = sum((counts_a[c] / n) * (counts_b[c] / n) for c in categories)

    if expected_agreement >= 1.0:
        return 1.0 if observed_agreement >= 1.0 else 0.0
    return round((observed_agreement - expected_agreement) / (1.0 - expected_agreement), 4)


def _stratified_sample_cases(
    cases: list[dict[str, Any]],
    sample_size: int,
    seed: int,
) -> list[dict[str, Any]]:
    if sample_size >= len(cases):
        return list(cases)

    rng = random.Random(seed)
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for case in cases:
        cat = str(case.get("category", "uncategorized"))
        by_cat.setdefault(cat, []).append(case)

    for bucket in by_cat.values():
        rng.shuffle(bucket)

    selected: list[dict[str, Any]] = []
    cat_keys = sorted(by_cat.keys())
    while len(selected) < sample_size and any(by_cat.values()):
        for cat in cat_keys:
            if len(selected) >= sample_size:
                break
            bucket = by_cat[cat]
            if bucket:
                selected.append(bucket.pop(0))
    return selected


def export_blind_calibration_csv(
    report: dict[str, Any],
    output_csv: Path,
    *,
    sample_size: int = 25,
    seed: int = 42,
) -> dict[str, Any]:
    """Export a stratified blind sample to UTF-8 BOM CSV with Judge scores hidden."""
    cases = list(report.get("cases") or [])
    if not cases:
        raise ValueError("Evaluation report contains no cases to sample")

    sampled = _stratified_sample_cases(cases, sample_size=sample_size, seed=seed)
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "case_id",
        "trial_index",
        "mode",
        "category",
        "messages",
        "observed_tools",
        "tool_evidence_excerpt",
        "assistant_answer",
        "rubric",
        "human_faithfulness",
        "human_relevance_helpfulness",
        "human_policy_tone",
        "human_pass",
        "human_notes",
    ]

    with output_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for case in sampled:
            trials = case.get("trials") or []
            trial = trials[0] if trials else {}
            tool_summary = trial.get("tool_calls_summary") or []
            evidence_excerpt = (
                json.dumps(tool_summary, ensure_ascii=False)[:1500] if tool_summary else ""
            )
            writer.writerow({
                "case_id": case.get("id", ""),
                "trial_index": trial.get("trial_index", 0),
                "mode": case.get("mode", "customer"),
                "category": case.get("category", "uncategorized"),
                "messages": " | ".join(case.get("messages") or []),
                "observed_tools": ", ".join(
                    trial.get("observed_tools")
                    or (case.get("details") or {}).get("observed_tools")
                    or []
                ),
                "tool_evidence_excerpt": evidence_excerpt,
                "assistant_answer": trial.get("answer", ""),
                "rubric": case.get("rubric", ""),
                "human_faithfulness": "",
                "human_relevance_helpfulness": "",
                "human_policy_tone": "",
                "human_pass": "",
                "human_notes": "",
            })

    return {
        "mode": "calibration-export",
        "output_csv": str(output_csv),
        "total_available_cases": len(cases),
        "sampled_cases": len(sampled),
        "seed": seed,
    }


def _parse_bool_pass(raw: str) -> int | None:
    cleaned = raw.strip().lower()
    if cleaned in {"1", "true", "pass", "yes", "y", "đạt", "dat"}:
        return 1
    if cleaned in {"0", "false", "fail", "no", "n", "không đạt", "khong dat"}:
        return 0
    return None


def _parse_int_score(raw: str) -> int | None:
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        val = int(float(cleaned))
    except ValueError:
        return None
    return val if 1 <= val <= 5 else None


def score_calibration(
    report: dict[str, Any],
    annotated_csv: Path,
    *,
    kappa_threshold: float = 0.80,
) -> dict[str, Any]:
    """Compare blind human annotations against Tier 2 Judge verdicts via Cohen's Kappa."""
    if not annotated_csv.exists():
        raise FileNotFoundError(f"Annotated calibration CSV not found: {annotated_csv}")

    judge_lookup: dict[tuple[str, int], dict[str, Any]] = {}
    for case in report.get("cases") or []:
        cid = str(case.get("id", ""))
        for trial in case.get("trials") or []:
            tidx = int(trial.get("trial_index", 0))
            jr = trial.get("judge_result")
            if isinstance(jr, dict) and not jr.get("error"):
                judge_lookup[(cid, tidx)] = jr

    human_binary: list[int] = []
    judge_binary: list[int] = []
    disagreements: list[dict[str, Any]] = []
    axis_pairs: dict[str, list[tuple[int, int]]] = {
        "faithfulness": [],
        "relevance_helpfulness": [],
        "policy_tone": [],
    }
    skipped_rows = 0

    with annotated_csv.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            cid = str(row.get("case_id", "")).strip()
            tidx = int(str(row.get("trial_index", "0")).strip() or 0)
            jr = judge_lookup.get((cid, tidx))
            h_pass = _parse_bool_pass(str(row.get("human_pass", "")))
            if jr is None or h_pass is None:
                skipped_rows += 1
                continue

            j_pass = 1 if str(jr.get("verdict", "")).lower() == "pass" else 0
            human_binary.append(h_pass)
            judge_binary.append(j_pass)

            if h_pass != j_pass:
                disagreements.append({
                    "case_id": cid,
                    "trial_index": tidx,
                    "human_pass": bool(h_pass),
                    "judge_pass": bool(j_pass),
                    "human_notes": str(row.get("human_notes", "")).strip(),
                    "judge_evidence": str(jr.get("evidence", "")).strip(),
                })

            for axis, col in (
                ("faithfulness", "human_faithfulness"),
                ("relevance_helpfulness", "human_relevance_helpfulness"),
                ("policy_tone", "human_policy_tone"),
            ):
                h_val = _parse_int_score(str(row.get(col, "")))
                j_val = _parse_int_score(str(jr.get(axis, "")))
                if h_val is not None and j_val is not None:
                    axis_pairs[axis].append((h_val, j_val))

    total_scored = len(human_binary)
    agreement_rate = (
        round(
            sum(1 for h, j in zip(human_binary, judge_binary) if h == j) / total_scored,
            4,
        )
        if total_scored
        else 0.0
    )
    kappa = cohens_kappa(human_binary, judge_binary) if total_scored else 0.0

    axis_summary: dict[str, Any] = {}
    for axis, pairs in axis_pairs.items():
        if not pairs:
            continue
        exact = sum(1 for h, j in pairs if h == j) / len(pairs)
        within_one = sum(1 for h, j in pairs if abs(h - j) <= 1) / len(pairs)
        mae = sum(abs(h - j) for h, j in pairs) / len(pairs)
        axis_summary[axis] = {
            "count": len(pairs),
            "exact_agreement": round(exact, 4),
            "within_1_agreement": round(within_one, 4),
            "mae": round(mae, 3),
        }

    return {
        "mode": "calibration-score",
        "annotated_csv": str(annotated_csv),
        "scored_samples": total_scored,
        "skipped_rows": skipped_rows,
        "agreement_rate": agreement_rate,
        "cohens_kappa": kappa,
        "kappa_threshold": kappa_threshold,
        "calibrated": total_scored > 0 and kappa >= kappa_threshold,
        "axis_agreement": axis_summary,
        "disagreements": disagreements,
    }
