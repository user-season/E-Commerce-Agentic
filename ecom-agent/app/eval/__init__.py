"""Hybrid 3-tier evaluation package for ecom-agent (Code + LLM-as-a-Judge + Calibration)."""

from app.eval.calibration import cohens_kappa, export_blind_calibration_csv, score_calibration
from app.eval.graders import (
    SUPPORTED_OUTCOMES,
    compute_pass_at_k,
    compute_pass_pow_k,
    evaluate_code_tier,
    grade_filters,
    grade_hard_grounding,
    grade_outcome,
    grade_tools,
)
from app.eval.judge import LLMJudge, combine_hybrid_scores
from app.eval.reporting import (
    compare_reports,
    evaluate_release_gate,
    render_comparison_markdown,
    render_markdown_report,
)
from app.eval.runner import (
    DEFAULT_DATASET_PATH,
    DEFAULT_SELLER_DATASET_PATH,
    load_eval_dataset,
    run_live_eval,
    run_offline_audit,
    summarize_traces,
)

__all__ = [
    "DEFAULT_DATASET_PATH",
    "DEFAULT_SELLER_DATASET_PATH",
    "LLMJudge",
    "SUPPORTED_OUTCOMES",
    "cohens_kappa",
    "combine_hybrid_scores",
    "compare_reports",
    "compute_pass_at_k",
    "compute_pass_pow_k",
    "evaluate_code_tier",
    "evaluate_release_gate",
    "export_blind_calibration_csv",
    "grade_filters",
    "grade_hard_grounding",
    "grade_outcome",
    "grade_tools",
    "load_eval_dataset",
    "render_comparison_markdown",
    "render_markdown_report",
    "run_live_eval",
    "run_offline_audit",
    "score_calibration",
    "summarize_traces",
]
