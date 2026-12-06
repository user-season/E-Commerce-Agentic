# So sánh Phiên bản Đánh giá (Baseline vs Candidate)

- **Baseline Prompt:** `v2.0` (Release Gate: `False`)
- **Candidate Prompt:** `v2.0` (Release Gate: `False`)
- **Tổng ca chung:** 62 · **Cải thiện:** +3 · **Suy giảm (Regressions):** -2

| Chỉ số | Baseline | Candidate | Chênh lệch (Δ) |
| --- | ---: | ---: | ---: |
| `pass_rate` | 0.8871 | 0.9032 | +0.0161 |
| `pass_at_k` | 0.8871 | 0.9032 | +0.0161 |
| `pass_pow_k` | 0.8871 | 0.9032 | +0.0161 |
| `hard_grounding_safety_rate` | 0.9839 | 0.9516 | -0.0323 |
| `tool_filter_pass_pow_k` | 0.9032 | 0.9516 | +0.0484 |
| `hybrid_score_avg` | 95.0 | 95.5 | +0.5 |
| `tool_f1_avg` | 0.9633 | 0.9679 | +0.0046 |
| `judge_faithfulness` | — | — | — |
| `judge_overall` | — | — | — |
| `latency_p50_ms` | 11921.5 | 11860.0 | -61.5 |
| `latency_p95_ms` | 29859.0 | 26469.0 | -3390.0 |
| `input_tokens` | 566263 | 595107 | +28844.0 |
| `output_tokens` | 29372 | 28842 | -530.0 |
| `cache_hit_rate` | 0.6718 | 0.6139 | -0.0579 |

## Các ca suy giảm (Regressions)

- `seller-competitor-benchmark` (catalog_and_inventory): ungrounded VND price '250.000' in answer not found in tool outputs
- `seller-pending-orders` (orders_and_inbox): ungrounded VND price '23.340.000' in answer not found in tool outputs

## Các ca cải thiện (Improvements)

- `clear-price-filter` (catalog_search)
- `seller-hitl-propose-adjust-stock` (hitl_actions)
- `sort-top-rated` (catalog_search)
