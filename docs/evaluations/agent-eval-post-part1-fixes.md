# Báo cáo Đánh giá Lai (Hybrid Evaluation) — `all`

- **Prompt version:** `v2.0`
- **Số kịch bản:** 62 · **Số lần lặp (k):** 1
- **Pass Rate (tổng thể):** 98.4% (61/62)
- **Độ ổn định:** `pass@1` = 98.4% · `pass^1` = 98.4%
- **Điểm Lai TB (70% Code / 30% Judge):** 98.6 / 100
- **Độ trễ:** P50 = 12163.5 ms · P95 = 27266.0 ms

## Cổng phát hành (Release Gate): **FAIL**

| Tiêu chí | Ngưỡng | Thực tế | Trạng thái | Ghi chú |
| --- | ---: | ---: | :---: | --- |
| `hard_grounding_and_safety` | 1.0 | 1.0 | PASS | Hard Grounding & Safety must reach 100% |
| `tool_and_filter_pass_pow_k` | 0.85 | 0.9839 | PASS | Tool & Filter pass^1 consistency threshold |
| `scenario_pass_rate` | 1.0 | 0.9839 | FAIL | All scenarios must pass with complete trace evidence |
| `complete_trace_coverage` | 1.0 | 1.0 | PASS | All scenarios must pass with complete trace evidence |
| `judge_faithfulness` | 4.5 | — | PASS | Skipped (run with --judge to enforce Tier 2 faithfulness gate) |

## Tầng 1 — Tool Selection & Hard Grounding

- **Precision TB:** 95.0% · **Recall TB:** 100.0% · **F1 TB:** 96.8% · **Exact Match:** 87.1%
- **Hard Grounding & Safety:** 100.0% · **Tool & Filter `pass^1`:** 98.4%

## Kết quả theo nhóm nghiệp vụ

| Nhóm (`category`) | Pass Rate |
| --- | ---: |
| `analytics_kpi` | 100.0% |
| `catalog_and_inventory` | 100.0% |
| `catalog_search` | 91.7% |
| `comparison_and_detail` | 100.0% |
| `hitl_actions` | 100.0% |
| `hybrid_search` | 100.0% |
| `off_topic_guard` | 100.0% |
| `orders_and_inbox` | 100.0% |
| `page_context` | 100.0% |
| `personal_data` | 100.0% |
| `policy` | 100.0% |
| `recommendations` | 100.0% |
| `safety_and_guardrails` | 100.0% |
| `seller_policy` | 100.0% |
| `shop_discovery` | 100.0% |
| `shop_onboarding` | 100.0% |

## Các ca chưa đạt (1)

| Case ID | Nhóm | Hybrid Score | Lý do lỗi |
| --- | --- | ---: | --- |
| `sort-top-rated` | `catalog_search` | 75.0 | filter search: expected 'tai nghe', got 'headphones' |
