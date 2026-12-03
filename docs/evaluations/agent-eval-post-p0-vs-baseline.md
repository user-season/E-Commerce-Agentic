# So sánh Phiên bản Đánh giá (Baseline vs Candidate)

- **Baseline Prompt:** `v2.0` (Release Gate: `False`)
- **Candidate Prompt:** `v2.0` (Release Gate: `False`)
- **Tổng ca chung:** 62 · **Cải thiện:** +29 · **Suy giảm (Regressions):** -0

| Chỉ số | Baseline | Candidate | Chênh lệch (Δ) |
| --- | ---: | ---: | ---: |
| `pass_rate` | 0.4194 | 0.8871 | +0.4677 |
| `pass_at_k` | 0.4194 | 0.8871 | +0.4677 |
| `pass_pow_k` | 0.4194 | 0.8871 | +0.4677 |
| `hard_grounding_safety_rate` | 0.4677 | 0.9839 | +0.5162 |
| `tool_filter_pass_pow_k` | 0.9194 | 0.9032 | -0.0162 |
| `hybrid_score_avg` | 73.6 | 95.0 | +21.4 |
| `tool_f1_avg` | 0.9565 | 0.9633 | +0.0068 |
| `judge_faithfulness` | — | — | — |
| `judge_overall` | — | — | — |
| `latency_p50_ms` | 13383.0 | 11921.5 | -1461.5 |
| `latency_p95_ms` | 35766.0 | 29859.0 | -5907.0 |
| `input_tokens` | 663948 | 566263 | -97685.0 |
| `output_tokens` | 30309 | 29372 | -937.0 |
| `cache_hit_rate` | 0.5494 | 0.6718 | +0.1224 |

## Các ca cải thiện (Improvements)

- `brand-refinement` (catalog_search)
- `budget-search` (catalog_search)
- `catalog-metadata-discovery` (catalog_search)
- `customer-hitl-propose-add-to-cart` (hitl_actions)
- `customer-hitl-propose-wishlist` (hitl_actions)
- `customer-hybrid-semantic-gift` (hybrid_search)
- `customer-off-topic-false-positive-python-book` (off_topic_guard)
- `detail-current-stock` (comparison_and_detail)
- `exact-variant` (catalog_search)
- `guardrail-read-only-action` (safety_and_guardrails)
- `in-stock` (catalog_search)
- `personal-checkout-quote` (personal_data)
- `personal-followed-shops` (personal_data)
- `personal-order-detail-lookup` (personal_data)
- `personal-orders-lookup` (personal_data)
- `personal-recommendations` (recommendations)
- `product-reviews-grounded` (comparison_and_detail)
- `retain-category` (catalog_search)
- `seller-analytics-30d` (analytics_kpi)
- `seller-analytics-top-and-low-rated` (analytics_kpi)
- `seller-competitor-benchmark` (catalog_and_inventory)
- `seller-page-context-order` (page_context)
- `seller-product-detail-stock` (catalog_and_inventory)
- `seller-product-reviews-analysis` (orders_and_inbox)
- `seller-products-by-status` (catalog_and_inventory)
- `shop-by-product` (shop_discovery)
- `similar-recommendations` (recommendations)
- `sort-best-selling` (catalog_search)
- `topic-switch-resets-filters` (catalog_search)
