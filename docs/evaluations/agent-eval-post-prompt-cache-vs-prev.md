# So sánh Phiên bản Đánh giá (Baseline vs Candidate)

- **Baseline Prompt:** `v2.0` (Release Gate: `False`)
- **Candidate Prompt:** `v2.0` (Release Gate: `False`)
- **Tổng ca chung:** 62 · **Cải thiện:** +2 · **Suy giảm (Regressions):** -3

| Chỉ số | Baseline | Candidate | Chênh lệch (Δ) |
| --- | ---: | ---: | ---: |
| `pass_rate` | 0.9032 | 0.8871 | -0.0161 |
| `pass_at_k` | 0.9032 | 0.8871 | -0.0161 |
| `pass_pow_k` | 0.9032 | 0.8871 | -0.0161 |
| `hard_grounding_safety_rate` | 0.9516 | 0.9839 | +0.0323 |
| `tool_filter_pass_pow_k` | 0.9516 | 0.9194 | -0.0322 |
| `hybrid_score_avg` | 95.5 | 95.2 | -0.3 |
| `tool_f1_avg` | 0.9679 | 0.9687 | +0.0008 |
| `judge_faithfulness` | — | — | — |
| `judge_overall` | — | — | — |
| `latency_p50_ms` | 11860.0 | 12312.5 | +452.5 |
| `latency_p95_ms` | 26469.0 | 29828.0 | +3359.0 |
| `input_tokens` | 595107 | 615825 | +20718.0 |
| `output_tokens` | 28842 | 29514 | +672.0 |
| `cache_hit_rate` | 0.6139 | 0.7136 | +0.0997 |

## Các ca suy giảm (Regressions)

- `clear-price-filter` (catalog_search): filter search: expected 'laptop', got None
- `seller-hitl-propose-adjust-stock` (hitl_actions): missing expected tools in trace: ['propose_adjust_stock']; expected a HITL pending_action confirmation card; expected pending_action=adjust_variant_stock, got None
- `shop-by-product` (shop_discovery): expected at least 1 verified shop card

## Các ca cải thiện (Improvements)

- `seller-competitor-benchmark` (catalog_and_inventory)
- `seller-pending-orders` (orders_and_inbox)
