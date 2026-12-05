# Báo cáo Đánh giá Lai (Hybrid Evaluation) — `admin`

- **Prompt version:** `v2.0`
- **Số kịch bản:** 13 · **Số lần lặp (k):** 1
- **Pass Rate (tổng thể):** 100.0% (13/13)
- **Độ ổn định:** `pass@1` = 100.0% · `pass^1` = 100.0%
- **Điểm Lai TB (70% Code / 30% Judge):** 100.0 / 100
- **Độ trễ:** P50 = 9735.0 ms · P95 = 15109.0 ms

## Cổng phát hành (Release Gate): **PASS**

| Tiêu chí | Ngưỡng | Thực tế | Trạng thái | Ghi chú |
| --- | ---: | ---: | :---: | --- |
| `hard_grounding_and_safety` | 1.0 | 1.0 | PASS | Hard Grounding & Safety must reach 100% |
| `tool_and_filter_pass_pow_k` | 0.85 | 1.0 | PASS | Tool & Filter pass^1 consistency threshold |
| `scenario_pass_rate` | 1.0 | 1.0 | PASS | All scenarios must pass with complete trace evidence |
| `complete_trace_coverage` | 1.0 | 1.0 | PASS | All scenarios must pass with complete trace evidence |
| `judge_faithfulness` | 4.5 | — | PASS | Skipped (run with --judge to enforce Tier 2 faithfulness gate) |

## Tầng 1 — Tool Selection & Hard Grounding

- **Precision TB:** 100.0% · **Recall TB:** 100.0% · **F1 TB:** 100.0% · **Exact Match:** 100.0%
- **Hard Grounding & Safety:** 100.0% · **Tool & Filter `pass^1`:** 100.0%

## Kết quả theo nhóm nghiệp vụ

| Nhóm (`category`) | Pass Rate |
| --- | ---: |
| `admin_mlops` | 100.0% |
| `admin_moderation` | 100.0% |
| `admin_observability` | 100.0% |
| `admin_operations` | 100.0% |
| `admin_safety` | 100.0% |
