"""Regression coverage for release readiness and bounded grounding evidence."""

import asyncio
import json

import pytest

from app.eval import runner
from app.eval.graders import grade_hard_grounding
from app.eval.judge import build_judge_user_prompt, combine_hybrid_scores
from app.eval.reporting import evaluate_release_gate
from app.eval.schemas import CodeGraderResult, EvalCase, JudgeGraderResult
from app.infrastructure.telemetry import TurnTrace


def _ready_report():
    return {
        "pass_rate": 1.0,
        "hard_grounding_safety_rate": 1.0,
        "tool_filter_pass_pow_k": 1.0,
        "trace_coverage_rate": 1.0,
    }


def test_outcome_failures_block_release():
    report = _ready_report()
    assert evaluate_release_gate(report)["passed"]
    report["pass_rate"] = 0.0
    assert not evaluate_release_gate(report)["passed"]


@pytest.mark.parametrize("graded,failed", [(0, 2), (1, 1)])
def test_requested_judge_outages_block_release_and_trial(graded, failed):
    report = {**_ready_report(), "judge_metrics": {
        "graded_trials": graded, "failed_judge_calls": failed,
        "expected_trials": 2, "avg_faithfulness": 5.0 if graded else None,
    }}
    assert not evaluate_release_gate(report)["passed"]
    error = JudgeGraderResult(
        faithfulness=1, relevance_helpfulness=1, policy_tone=1,
        average_score=1, normalized_score=0, verdict="fail", judge_model="stub",
        error="judge unavailable",
    )
    code = CodeGraderResult(passed=True, score=100)
    assert combine_hybrid_scores(code, None) == (100, True)
    assert combine_hybrid_scores(code, error)[1] is False


def test_live_cli_returns_failure_for_outcome_only_failure(tmp_path, monkeypatch, capsys):
    case = EvalCase(id="outcome", messages=["help"], expected_outcome="ask_clarification")
    monkeypatch.setattr(runner, "_resolve_suite_cases", lambda *a, **kw: [case])

    async def execute(*args, **kwargs):
        payload = {"answer": "Hello."}
        return {"trial_index": 0, "conversation_id": "conv", "last_payload": payload,
                "turn_payloads": [payload], "request_failures": [], "latency_ms": 1}

    monkeypatch.setattr(runner, "_execute_trial", execute)
    path = tmp_path / "trace.jsonl"
    path.write_text(json.dumps({"conversation_id": "conv", "tools_used": []}), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["eval", "--mode", "live", "--token", "fake",
                                    "--trace-file", str(path)])
    assert runner.main() == 1
    report = json.loads(capsys.readouterr().out)
    assert report["hard_grounding_safety_rate"] == 1.0
    assert report["tool_filter_pass_pow_k"] == 1.0
    assert report["cases"][0]["trials"][0]["code_result"]["outcome_failures"]


@pytest.mark.parametrize("failed_calls", [1, 2])
def test_live_judge_outages_are_visible_in_trial_failures(tmp_path, monkeypatch, failed_calls):
    case = EvalCase(id="judge", messages=["help"])
    monkeypatch.setattr(runner, "_resolve_suite_cases", lambda *a, **kw: [case])

    async def execute(*args, **kwargs):
        payload = {"answer": "Checked."}
        return {"trial_index": args[-1], "conversation_id": "conv",
                "last_payload": payload, "turn_payloads": [payload],
                "request_failures": [], "latency_ms": 1}

    class Judge:
        model = "stub"
        calls = 0

        async def grade(self, *args, **kwargs):
            self.calls += 1
            return JudgeGraderResult(
                faithfulness=5, relevance_helpfulness=5, policy_tone=5,
                average_score=5, normalized_score=100, verdict="pass", judge_model=self.model,
                error="unavailable" if self.calls <= failed_calls else None,
            )

    monkeypatch.setattr(runner, "_execute_trial", execute)
    path = tmp_path / "trace.jsonl"
    path.write_text(json.dumps({"conversation_id": "conv", "tools_used": []}), encoding="utf-8")
    report = asyncio.run(runner.run_live_eval("http://unused.invalid", "fake", trials=2,
                                             trace_path=path, judge=Judge()))
    assert not report["release_gate"]["passed"]
    assert report["judge_metrics"]["failed_judge_calls"] == failed_calls
    trials = report["cases"][0]["trials"]
    assert all(not trial["passed"] for trial in trials[:failed_calls])
    assert all("judge evaluation unavailable" in trial["failures"][0]
               for trial in trials[:failed_calls])


@pytest.mark.parametrize("coverage", [0.0, 0.9])
def test_incomplete_trace_coverage_blocks_release_even_above_tool_threshold(coverage):
    report = {**_ready_report(), "trace_coverage_rate": coverage}
    assert not evaluate_release_gate(report)["passed"]


@pytest.mark.parametrize("trace_count,duplicate", [(0, False), (1, False), (2, False), (2, True)])
def test_live_eval_requires_trace_for_every_turn(tmp_path, monkeypatch, trace_count, duplicate):
    case = EvalCase(id="trace", messages=["find", "detail"], expected_tools=["search_products"])
    monkeypatch.setattr(runner, "_resolve_suite_cases", lambda *a, **kw: [case])

    async def execute(*args, **kwargs):
        payload = {"answer": "Checked.", "products": [], "applied_filters": {}}
        return {"trial_index": 0, "conversation_id": "conv", "last_payload": payload,
                "turn_payloads": [payload, payload], "request_failures": [], "latency_ms": 1}

    monkeypatch.setattr(runner, "_execute_trial", execute)
    path = tmp_path / "trace.jsonl"
    path.write_text("\n".join(json.dumps({
        "conversation_id": "conv", "tools_used": ["search_products"], "trace_id": "same" if duplicate else str(index),
    }) for index in range(trace_count)), encoding="utf-8")
    report = asyncio.run(runner.run_live_eval("http://unused.invalid", "fake", trace_path=path))
    complete = trace_count == 2 and not duplicate
    assert report["tool_filter_pass_pow_k"] == float(complete)
    assert report["release_gate"]["passed"] is complete


def test_counts_cannot_ground_prices_or_ratings_but_typed_fields_can():
    payload = {"answer": "Gia 5.000 VND, 5 sao"}
    counts = [{"output": json.dumps({"stock": 5000, "quantity": 5})}]
    failures, _ = grade_hard_grounding(payload, mode="customer", user_messages=[],
                                      tool_call_details=counts)
    assert len(failures) == 2
    evidence = [{"output": json.dumps({"min_price": "5000", "average_rating": 5})}]
    assert grade_hard_grounding(payload, mode="customer", user_messages=[],
                                tool_call_details=evidence) == ([], [])
    assert grade_hard_grounding({"answer": "Ngan sach 5.000 VND"}, mode="customer",
                                user_messages=["Toi co 5.000 VND"],
                                tool_call_details=counts) == ([], [])
    assert grade_hard_grounding({"answer": "So luong 5"}, mode="customer",
                                user_messages=[], tool_call_details=counts) == ([], [])


def test_large_json_is_valid_and_explicitly_incomplete():
    trace = TurnTrace(conversation_id="conv", prompt_version="v", model="stub")
    record = trace.record_tool_payload(name="search_products", raw_arguments={}, output=json.dumps({
        "items": [{"name": "x" * 5000, "min_price": 1500000, "average_rating": 4.8}],
    })).to_dict()
    json.loads(record["output"])
    assert len(record["output"]) <= 4000
    assert record["output_complete"] is False
    failures, _ = grade_hard_grounding({"answer": "4.8 sao"}, mode="customer",
                                      user_messages=[], tool_call_details=[record])
    assert failures == ["incomplete tool evidence; grounding could not be evaluated"]


def test_marker_only_evidence_is_rejected_by_both_graders():
    details = [{"output": '{"evidence_incomplete":true}'}]
    failures, _ = grade_hard_grounding({"answer": "Checked."}, mode="customer",
                                      user_messages=[], tool_call_details=details)
    assert failures == ["incomplete tool evidence; grounding could not be evaluated"]
    with pytest.raises(ValueError, match="evidence"):
        build_judge_user_prompt(EvalCase(id="marker", messages=["help"]), answer="Checked.",
                                response_payload={}, tool_call_details=details)


def test_compact_json_preserves_complete_evidence():
    trace = TurnTrace(conversation_id="conv", prompt_version="v", model="stub")
    output = json.dumps({"items": [{"min_price": 1500000, "average_rating": 4.8}]}, indent=500)
    assert len(output) > 4000
    record = trace.record_tool_payload(name="search_products", raw_arguments={}, output=output)
    assert record.to_dict()["output_complete"] is True
    assert json.loads(record.output)["items"][0]["average_rating"] == 4.8


def test_judge_prompt_never_silently_clips_json_evidence():
    case = EvalCase(id="large", messages=["find"])
    details = [{"name": "search", "output": "x" * 3900} for _ in range(3)]
    with pytest.raises(ValueError, match="evidence"):
        build_judge_user_prompt(case, answer="Checked", response_payload={},
                                tool_call_details=details)


def test_monetary_analytics_and_order_fields_ground_vnd_prices_without_grounding_counts():
    analytics_evidence = [{
        "output": json.dumps({
            "revenue_delivered": "43635000.00",
            "revenue_in_progress": "1820000.00",
            "total_orders": 5000,
            "top_products": [{"product_name": "Phone", "units_sold": 10, "revenue": "6150000.00"}],
        })
    }]
    assert grade_hard_grounding(
        {"answer": "Doanh thu đã giao 43.635.000₫, đang xử lý 1.820.000₫, tổng 45.455.000₫, bán chạy 6.150.000₫."},
        mode="seller",
        user_messages=[],
        tool_call_details=analytics_evidence,
    ) == ([], [])

    order_evidence = [{
        "output": json.dumps({
            "page": 1,
            "total": 5000,
            "items": [{"order_number": "ORD-1", "total_amount": "420000.00", "shipping_amount": "0.00"}],
        })
    }]
    assert grade_hard_grounding(
        {"answer": "Đơn ORD-1 có tổng tiền 420.000₫."},
        mode="customer",
        user_messages=[],
        tool_call_details=order_evidence,
    ) == ([], [])
    # Integer PageMeta.total=5000 must still NOT ground a VND price of 5.000₫.
    failures, _ = grade_hard_grounding(
        {"answer": "Giá 5.000₫."},
        mode="customer",
        user_messages=[],
        tool_call_details=order_evidence,
    )
    assert len(failures) == 1


def test_trace_and_judge_support_configured_larger_complete_evidence_limits():
    trace = TurnTrace(
        conversation_id="conv",
        prompt_version="v",
        model="stub",
        max_tool_output_chars=16000,
    )
    big_json = json.dumps({"items": [{"name": "x" * 5000, "min_price": 1500000}]})
    record = trace.record_tool_payload(name="search_products", raw_arguments={}, output=big_json).to_dict()
    assert record["output_complete"] is True

    case = EvalCase(id="large-ok", messages=["find"])
    details = [{"name": "search", "output": json.dumps({"items": [{"name": "a" * 3500}]})} for _ in range(3)]
    prompt = build_judge_user_prompt(
        case,
        answer="Checked",
        response_payload={},
        tool_call_details=details,
        max_evidence_chars=32000,
    )
    assert "<tool_evidence>" in prompt


def test_merge_filters_resets_page_on_filter_change_when_page_omitted_and_respects_explicit_page():
    from app.domain.chat import ConversationState

    state = ConversationState().merge_filters(
        {"search": "điện thoại", "page": 2},
        reset_page_on_filter_change=True,
    )
    assert state.filters.page == 2

    # Adding brand="Samsung" with page=None (or omitted) resets page back to 1
    refined = state.merge_filters(
        {"search": "điện thoại", "brand": "Samsung"},
        reset_page_on_filter_change=True,
    )
    assert refined.filters.brand == "Samsung"
    assert refined.filters.search == "điện thoại"
    assert refined.filters.page == 1

    # Explicitly navigating to page=2 without changing any query filter keeps page=2
    paged = refined.merge_filters(
        {"search": "điện thoại", "brand": "Samsung", "page": 2},
        reset_page_on_filter_change=True,
    )
    assert paged.filters.page == 2


def test_search_shops_relaxes_brand_filter_when_combined_query_returns_empty():
    from uuid import UUID

    from app.application.tool_registry import ToolContext
    from app.application.tools.catalog import _handle_search_shops
    from app.domain.catalog import ShopCard, ShopPage
    from app.domain.chat import ConversationState

    shop_id = UUID("00000003-0000-0000-0004-000000000001")

    class _FakeCatalog:
        def __init__(self) -> None:
            self.calls = []

        async def search_shops(self, args):
            self.calls.append((args.brand, args.product_search))
            if args.brand is None and args.product_search == "Samsung":
                return ShopPage(
                    page=1,
                    page_size=20,
                    total=1,
                    total_pages=1,
                    items=[
                        ShopCard(
                            id=shop_id,
                            name="Công Nghệ Số TechZone",
                            slug="techzone",
                            status="active",
                        )
                    ],
                )
            return ShopPage(page=1, page_size=20, total=0, total_pages=0, items=[])

    catalog = _FakeCatalog()
    ctx = ToolContext(catalog=catalog, state=ConversationState())
    out = asyncio.run(
        _handle_search_shops({"brand": "Samsung", "product_search": "điện thoại Samsung"}, ctx)
    )
    assert shop_id in ctx.shops
    assert "Công Nghệ Số TechZone" in out
    assert ("Samsung", "điện thoại Samsung") in catalog.calls
    assert (None, "Samsung") in catalog.calls


def test_hard_grounding_accepts_exact_derived_price_diff_and_sum_while_rejecting_hallucinations():
    compare_evidence = [{
        "output": json.dumps({
            "comparable": True,
            "items": [
                {"name": "SP A", "price": "1250000.00"},
                {"name": "SP B", "price": "1000000.00"},
            ],
        })
    }]
    # Exact pairwise difference 1.250.000 - 1.000.000 = 250.000 is grounded
    assert grade_hard_grounding(
        {"answer": "SP B giá 1.000.000₫, rẻ hơn SP A (1.250.000₫) đúng 250.000₫."},
        mode="customer",
        user_messages=[],
        tool_call_details=compare_evidence,
    ) == ([], [])

    # Exact list sum of order subtotals is grounded
    orders_evidence = [{
        "output": json.dumps({
            "items": [
                {"order_number": "ORD-1", "subtotal_amount": "15000000.00"},
                {"order_number": "ORD-2", "subtotal_amount": "8340000.00"},
            ]
        })
    }]
    assert grade_hard_grounding(
        {"answer": "Tổng giá trị 2 đơn chờ xử lý là 23.340.000₫."},
        mode="seller",
        user_messages=[],
        tool_call_details=orders_evidence,
    ) == ([], [])

    # Invented price still fails hard grounding
    failures, _ = grade_hard_grounding(
        {"answer": "SP B rẻ hơn 500.000₫."},
        mode="customer",
        user_messages=[],
        tool_call_details=compare_evidence,
    )
    assert len(failures) == 1


def test_public_review_preserves_review_id_and_seller_reply_for_hitl_reply():
    from uuid import UUID

    from app.domain.catalog import PublicReview

    review = PublicReview.model_validate({
        "id": "00000005-0000-0000-0026-000000000257",
        "rating": 5,
        "comment": "Rất tốt",
        "created_at": "2026-10-26T00:00:00+00:00",
        "seller_reply": None,
    })
    assert review.id == UUID("00000005-0000-0000-0026-000000000257")
    assert review.seller_reply is None


