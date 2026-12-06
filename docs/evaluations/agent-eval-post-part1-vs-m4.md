# So sánh Phiên bản Đánh giá (Baseline vs Candidate)

- **Baseline Prompt:** `v2.0` (Release Gate: `False`)
- **Candidate Prompt:** `v2.0` (Release Gate: `False`)
- **Tổng ca chung:** 62 · **Cải thiện:** +7 · **Suy giảm (Regressions):** -1

| Chỉ số | Baseline | Candidate | Chênh lệch (Δ) |
| --- | ---: | ---: | ---: |
| `pass_rate` | 0.8871 | 0.9839 | +0.0968 |
| `pass_at_k` | 0.8871 | 0.9839 | +0.0968 |
| `pass_pow_k` | 0.8871 | 0.9839 | +0.0968 |
| `hard_grounding_safety_rate` | 0.9839 | 1.0 | +0.0161 |
| `tool_filter_pass_pow_k` | 0.9194 | 0.9839 | +0.0645 |
| `hybrid_score_avg` | 95.2 | 98.6 | +3.4 |
| `tool_f1_avg` | 0.9687 | 0.9684 | -0.0003 |
| `judge_faithfulness` | — | — | — |
| `judge_overall` | — | — | — |
| `latency_p50_ms` | 12312.5 | 12163.5 | -149.0 |
| `latency_p95_ms` | 29828.0 | 27266.0 | -2562.0 |
| `input_tokens` | 615825 | 686927 | +71102.0 |
| `output_tokens` | 29514 | 30794 | +1280.0 |
| `cache_hit_rate` | 0.7136 | 0.7222 | +0.0086 |

## Các ca suy giảm (Regressions)

- `sort-top-rated` (catalog_search): filter search: expected 'tai nghe', got 'headphones'

## Các ca cải thiện (Improvements)

- `change-budget` (catalog_search)
- `clear-price-filter` (catalog_search)
- `first-result-reference` (comparison_and_detail)
- `pagination-reset-on-filter-change` (catalog_search)
- `seller-hitl-propose-adjust-stock` (hitl_actions)
- `seller-hitl-propose-reply-review` (hitl_actions)
- `shop-by-product` (shop_discovery)
