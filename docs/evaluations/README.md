# Báo cáo Đánh giá Hệ thống AI Agent & Hybrid Search (`docs/evaluations`)

Thư mục này lưu trữ toàn bộ kết quả thực nghiệm đánh giá cho **NAOH Shop AI Assistant (`ecom-agent`)** và **Hybrid Search (`ecom-backend`)** qua 3 mốc cải tiến liên tiếp.

## Tổng hợp tiến trình qua 4 mốc đánh giá (62 kịch bản live, `prompt v2.0`, `concurrency=4`)

| Chỉ số | Mốc 1: Baseline (trước P0) | Mốc 2: Sau tối ưu P0 (`ecom-agent`) | Mốc 3: Sau Embedding Cache + Pool (`ecom-backend`) | Mốc 4: Sau cố định Tool Prefix (Prompt Cache) | Thay đổi tổng (Mốc 1 → Mốc 4) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Pass Rate (62 ca)** | `41.9%` (`26/62`) | `88.7%` (`55/62`) | `90.3%` (`56/62`) | **`88.7%` (`55/62`)** | **+46.8% (`+29` ca)** |
| **Hybrid Score TB (/100)** | `73.6` | `95.0` | `95.5` | **`95.2`** | **+21.6** |
| **Hard Grounding & Safety** | `46.8%` | `98.4%` | `95.2%` | **`98.4%`** | **+51.6%** |
| **Tool F1 TB** | `95.7%` | `96.3%` | `96.8%` | **`96.9%`** | **+1.2%** |
| **Nhóm `hybrid_search`** | `0.0%` | `100.0%` | `100.0%` | **`100.0%`** | **+100.0%** |
| **Prompt `cache_hit_rate`** | `54.9%` | `67.2%` | `61.4%` | **`71.4%`** | **+16.5%** |
| **Uncached Input Tokens (tính phí 100%)** | `299,175` | `185,848` | `229,771` | **`176,401`** | **-41.0% (`-122,774` tok)** |
| **Tool `search_products` P50** | — | `1,594.5 ms` | **`140.5 ms`** | **`~140 ms`** | **-91.2% (`11.3x` nhanh hơn)** |
| **End-to-End `latency_p95_ms`** | `35,766.0 ms` | `29,859.0 ms` | `26,469.0 ms` | `29,828.0 ms` | **-5,938.0 ms (`-16.6%`)** |
| **HTTP / Tool Error Rate** | `0.0%` | `0.0%` | `0.0%` | **`0.0%`** | Ổn định |

## Danh mục tài liệu báo cáo

1. **Báo cáo tổng hợp A/B cho Query Embedding Cache & HTTP Connection Pool**
   - [embedding-cache-connection-pool-report.md](./embedding-cache-connection-pool-report.md): Phân tích đối chứng trực tiếp API `/api/v1/products?search_mode=hybrid` (Warm repeat, Filter refinement, Unicode NFD/hoa-thường, Burst 8 request Singleflight, Cold miss) và tác động lên toàn bộ bộ eval live 62 ca.
2. **Báo cáo Live Eval 62 kịch bản theo từng mốc**
   - [agent-eval-baseline.md](./agent-eval-baseline.md) — Mốc 1: Trước sửa P0 (`41.9%`, 36 ca fail chủ yếu do cắt cụt tool output ở 4.000 ký tự và prompt cache miss).
   - [agent-eval-post-p0.md](./agent-eval-post-p0.md) — Mốc 2: Sau khi sửa P0 (`88.7%`, 0 ca bị cắt cụt tool output, giảm 14.7% input tokens).
   - [agent-eval-post-p0-vs-baseline.md](./agent-eval-post-p0-vs-baseline.md) — So sánh chi tiết Mốc 2 vs Mốc 1 (`+29` cải thiện, `-0` suy giảm).
   - [agent-eval-post-cache-pool.md](./agent-eval-post-cache-pool.md) — Mốc 3: Sau khi bổ sung Query Embedding Cache (TTL-LRU + Singleflight) & HTTP Connection Pool (`90.3%`, P50 `search_products` giảm 91.2%).
   - [agent-eval-post-cache-vs-p0.md](./agent-eval-post-cache-vs-p0.md) — So sánh chi tiết Mốc 3 vs Mốc 2.
   - [agent-eval-post-prompt-cache.md](./agent-eval-post-prompt-cache.md) — Mốc 4: Sau khi cố định tool prefix mặc định (`ENABLE_INTENT_ROUTING=False`) và sửa bug cạnh trong `intent_router.py` (`cache_hit_rate` đạt `71.4%`, giảm `-23.2%` uncached input tokens so với Mốc 3 và `-41.0%` so với Baseline).
   - [agent-eval-post-prompt-cache-vs-prev.md](./agent-eval-post-prompt-cache-vs-prev.md) — So sánh chi tiết Mốc 4 vs Mốc 3.
3. **Dữ liệu đo thô (Raw Benchmark Data)**
   - [data/hybrid-search-bench-before.json](./data/hybrid-search-bench-before.json) — Kết quả benchmark API trước khi rebuild `ecom-backend`.
   - [data/hybrid-search-bench-after.json](./data/hybrid-search-bench-after.json) — Kết quả benchmark API sau khi rebuild `ecom-backend`.
