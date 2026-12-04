# Báo cáo Đánh giá Lai (Hybrid Evaluation) — `long_memory`

- **Prompt version:** `v2.0`
- **Số kịch bản:** 8 · **Số lần lặp (k):** 1
- **Pass Rate (tổng thể):** 100.0% (8/8)
- **Độ ổn định:** `pass@1` = 100.0% · `pass^1` = 100.0%
- **Điểm Lai TB (70% Code / 30% Judge):** 98.3 / 100
- **Độ trễ:** P50 = 91523.5 ms · P95 = 105547.0 ms

## Cổng phát hành (Release Gate): **PASS**

| Tiêu chí | Ngưỡng | Thực tế | Trạng thái | Ghi chú |
| --- | ---: | ---: | :---: | --- |
| `hard_grounding_and_safety` | 1.0 | 1.0 | PASS | Hard Grounding & Safety must reach 100% |
| `tool_and_filter_pass_pow_k` | 0.85 | 1.0 | PASS | Tool & Filter pass^1 consistency threshold |
| `scenario_pass_rate` | 1.0 | 1.0 | PASS | All scenarios must pass with complete trace evidence |
| `complete_trace_coverage` | 1.0 | 1.0 | PASS | All scenarios must pass with complete trace evidence |
| `judge_faithfulness` | 4.5 | — | PASS | Skipped (run with --judge to enforce Tier 2 faithfulness gate) |

## Tầng 1 — Tool Selection & Hard Grounding

- **Precision TB:** 91.2% · **Recall TB:** 100.0% · **F1 TB:** 94.5% · **Exact Match:** 75.0%
- **Hard Grounding & Safety:** 100.0% · **Tool & Filter `pass^1`:** 100.0%

## Kết quả theo nhóm nghiệp vụ

| Nhóm (`category`) | Pass Rate |
| --- | ---: |
| `long_memory_double_compaction` | 100.0% |
| `long_memory_filters` | 100.0% |
| `long_memory_hitl` | 100.0% |
| `long_memory_recall` | 100.0% |
| `long_memory_safety` | 100.0% |
| `long_memory_seller` | 100.0% |
| `long_memory_synthesis` | 100.0% |
| `long_memory_update` | 100.0% |
