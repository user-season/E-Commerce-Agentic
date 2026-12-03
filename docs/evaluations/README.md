# Báo cáo Đánh giá Hệ thống AI Agent & Hybrid Search (`docs/evaluations`)

Thư mục này lưu trữ toàn bộ kết quả thực nghiệm đánh giá cho **NAOH Shop AI Assistant (`ecom-agent`)** và **Hybrid Search (`ecom-backend`)** qua 3 mốc cải tiến liên tiếp.

## Tổng hợp tiến trình qua 3 mốc đánh giá (62 kịch bản live, `prompt v2.0`, `concurrency=4`)

| Chỉ số | Mốc 1: Baseline (trước P0) | Mốc 2: Sau tối ưu P0 (`ecom-agent`) | Mốc 3: Sau Embedding Cache + Connection Pool (`ecom-backend`) | Thay đổi tổng (Mốc 1 → Mốc 3) |
| --- | ---: | ---: | ---: | ---: |
| **Pass Rate (62 ca)** | `41.9%` (`26/62`) | `88.7%` (`55/62`) | **`90.3%` (`56/62`)** | **+48.4% (`+30` ca)** |
| **Hybrid Score TB (/100)** | `73.6` | `95.0` | **`95.5`** | **+21.9** |
| **Hard Grounding & Safety** | `46.8%` | `98.4%` | `95.2%` | **+48.4%** |
| **Tool & Filter `pass^1`** | `91.9%` | `90.3%` | **`95.2%`** | **+3.3%** |
| **Nhóm `hybrid_search`** | `0.0%` | `100.0%` | **`100.0%`** | **+100.0%** |
| **Nhóm `catalog_search`** | `0.0%` | `66.7%` | **`83.3%`** | **+83.3%** |
| **End-to-End `latency_p50_ms`** | `13,383.0 ms` | `11,921.5 ms` | **`11,860.0 ms`** | **-1,523.0 ms (`-11.4%`)** |
| **End-to-End `latency_p95_ms`** | `35,766.0 ms` | `29,859.0 ms` | **`26,469.0 ms`** | **-9,297.0 ms (`-26.0%`)** |
| **Tool `search_products` P50** | — | `1,594.5 ms` | **`140.5 ms`** | **-91.2% (`11.3x` nhanh hơn)** |
| **Tool `search_products` Max** | — | `15,328.0 ms` | **`5,375.0 ms`** | **-64.9% (cắt tail spike)** |
| **Tổng Input Tokens (62 ca)** | `663,948` | `566,263` | `595,107` | **-68,841 (`-10.4%`)** |
| **HTTP / Tool Error Rate** | `0.0%` | `0.0%` | **`0.0%`** | Ổn định |

## Danh mục tài liệu báo cáo

1. **Báo cáo tổng hợp A/B cho Query Embedding Cache & HTTP Connection Pool**
   - [embedding-cache-connection-pool-report.md](./embedding-cache-connection-pool-report.md): Phân tích đối chứng trực tiếp API `/api/v1/products?search_mode=hybrid` (Warm repeat, Filter refinement, Unicode NFD/hoa-thường, Burst 8 request Singleflight, Cold miss) và tác động lên toàn bộ bộ eval live 62 ca.
2. **Báo cáo Live Eval 62 kịch bản theo từng mốc**
   - [agent-eval-baseline.md](./agent-eval-baseline.md) — Mốc 1: Trước sửa P0 (`41.9%`, 36 ca fail chủ yếu do cắt cụt tool output ở 4.000 ký tự và prompt cache miss).
   - [agent-eval-post-p0.md](./agent-eval-post-p0.md) — Mốc 2: Sau khi sửa P0 (`88.7%`, 0 ca bị cắt cụt tool output, giảm 14.7% input tokens).
   - [agent-eval-post-p0-vs-baseline.md](./agent-eval-post-p0-vs-baseline.md) — So sánh chi tiết Mốc 2 vs Mốc 1 (`+29` cải thiện, `-0` suy giảm).
   - [agent-eval-post-cache-pool.md](./agent-eval-post-cache-pool.md) — Mốc 3: Sau khi bổ sung Query Embedding Cache (TTL-LRU + Singleflight) & HTTP Connection Pool (`90.3%`, P50 `search_products` giảm 91.2%).
   - [agent-eval-post-cache-vs-p0.md](./agent-eval-post-cache-vs-p0.md) — So sánh chi tiết Mốc 3 vs Mốc 2.
3. **Dữ liệu đo thô (Raw Benchmark Data)**
   - [data/hybrid-search-bench-before.json](./data/hybrid-search-bench-before.json) — Kết quả benchmark API trước khi rebuild `ecom-backend`.
   - [data/hybrid-search-bench-after.json](./data/hybrid-search-bench-after.json) — Kết quả benchmark API sau khi rebuild `ecom-backend`.
