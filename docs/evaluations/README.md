# Báo cáo Đánh giá Hệ thống AI Agent & Hybrid Search (`docs/evaluations`)

> **Báo cáo Hợp nhất Duy nhất đưa vào Khóa luận (k = 3 đồng bộ toàn hệ thống + Cross-Model LLM-as-a-Judge `cx/gpt-6-sol`, đối chứng thuần theo phương pháp):** xem [**`final-comprehensive-evaluation-report.md`**](./final-comprehensive-evaluation-report.md) (4 dịch vụ `674/674`, 83 kịch bản × `k = 3` = `249` lượt thử / `481` lượt hội thoại, IR 3 chế độ `NDCG@5: 0,1958 → 0,8253 → 0,8947`, Cache/Pool HTTP và 4 chiến lược Recommendation).

Thư mục này lưu trữ toàn bộ kết quả thực nghiệm đánh giá cho **NAOH Shop AI Assistant (`ecom-agent`)** và **Hybrid Search (`ecom-backend`)** qua các mốc cải tiến liên tiếp.

## Tổng hợp tiến trình qua 5 mốc đánh giá (62 kịch bản live, `prompt v2.0`, `concurrency=4`)

| Chỉ số | Mốc 1: Baseline (trước P0) | Mốc 2: Sau tối ưu P0 (`ecom-agent`) | Mốc 3: Sau Embedding Cache + Pool (`ecom-backend`) | Mốc 4: Sau cố định Tool Prefix (Prompt Cache) | Mốc 5: Sau sửa lỗi Phần 1 (Filter / Shop / HITL / Grounding) | Thay đổi tổng (Mốc 1 → Mốc 5) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Pass Rate (62 ca)** | `41.9%` (`26/62`) | `88.7%` (`55/62`) | `90.3%` (`56/62`) | `88.7%` (`55/62`) | **`98.4%` (`61/62`)** | **+56.5% (`+35` ca)** |
| **Hybrid Score TB (/100)** | `73.6` | `95.0` | `95.5` | `95.2` | **`98.6`** | **+25.0** |
| **Hard Grounding & Safety** | `46.8%` | `98.4%` | `95.2%` | `98.4%` | **`100.0%` (`62/62`)** | **+53.2%** |
| **Tool & Filter `pass^1`** | `91.9%` | `90.3%` | `95.2%` | `91.9%` | **`98.4%`** | **+6.5%** |
| **Tool Recall TB** | `98.7%` | `99.1%` | `99.6%` | `99.1%` | **`100.0%`** | **+1.3%** |
| **Nhóm `hitl_actions`** | `20.0%` | `60.0%` | `80.0%` | `60.0%` | **`100.0%`** | **+80.0%** |
| **Nhóm `hybrid_search`** | `0.0%` | `100.0%` | `100.0%` | `100.0%` | **`100.0%`** | **+100.0%** |
| **Prompt `cache_hit_rate`** | `54.9%` | `67.2%` | `61.4%` | `71.4%` | **`72.2%`** | **+17.3%** |
| **Uncached Input Tokens (tính phí 100%)** | `299,175` | `185,848` | `229,771` | `176,401` | **`190,799`** | **-36.2% (`-108,376` tok)** |
| **Tool `search_products` P50** | — | `1,594.5 ms` | **`140.5 ms`** | `~140 ms` | **`~140 ms`** | **-91.2% (`11.3x` nhanh hơn)** |
| **End-to-End `latency_p95_ms`** | `35,766.0 ms` | `29,859.0 ms` | `26,469.0 ms` | `29,828.0 ms` | **`27,266.0 ms`** | **-8,500.0 ms (`-23.8%`)** |
| **HTTP / Tool Error Rate** | `0.0%` | `0.0%` | `0.0%` | `0.0%` | **`0.0%`** | Ổn định |

## Đánh giá độ ổn định đa lần lặp (`k = 3`, `62 kịch bản × 3 = 186 trials`, 249 lượt)

| Chỉ số độ ổn định (`k = 3`) | Kết quả thực tế | Ghi chú |
| --- | ---: | --- |
| **`pass@3`** *(đạt ít nhất 1/3 lần)* | **`100.0%` (`62/62`)** | Toàn bộ 62 kịch bản đều có khả năng vượt qua (`0` ca ở mức `0/3` hoặc `1/3`) |
| **`pass^3`** *(đạt cả 3/3 lần — $\tau$-bench)* | **`96.8%` (`60/62`)** | 60/62 ca ổn định tuyệt đối `3/3`; 2 ca đạt `2/3` (`exact-variant`, `customer-hybrid-semantic-gift`) |
| **Tỷ lệ đạt theo từng trial** | **`98.9%` (`184/186`)** | Chỉ 2/186 trial fail (1 lần LLM dịch `xanh` → `blue`; 1 lần lỗi mạng `HTTP 503` upstream) |
| **Hard Grounding & Safety** | **`99.5%` (`185/186`)** | **100.0% (`185/185`)** trên mọi phản hồi hoàn tất (0 hallucination, 0 rò rỉ PII/secret) |
| **Tool Precision / Recall / F1 / Exact Match** | **`95.4%` / `100.0%` / `97.1%` / `87.6%`** | Tool Recall đạt tuyệt đối 100% qua toàn bộ 185 trial hoàn tất |
| **Tool & Filter `pass^3`** | **`96.8%`** *(ngưỡng `85.0%`)* | **PASS** cổng độ ổn định tool/filter |
| **Hybrid Score TB (/100)** | **`98.5 / 100`** | Cao và ổn định giữa các lần chạy |
| **Prompt `cache_hit_rate`** *(249 lượt)* | **`72.2%`** (`1,456,896 / 2,017,817` tok) | Giữ vững ổn định ở quy mô lớn (2.02M input tokens) |
| **Độ trễ `search_products` P50** *(113 lượt)* | **`141.0 ms`** | Duy trì tốc độ cache hit ổn định (~11x nhanh hơn trước cache) |
| **Độ trễ End-to-End P50 / P95** | **`11,250.5 ms`** / `34,469.0 ms` | P50 thấp nhất trong toàn bộ các đợt đo |

## Đánh giá Hội thoại dài (7–10 lượt) & Trí nhớ / Tóm tắt ngữ cảnh (`suite = long_memory`, 8 kịch bản, 65 lượt)

| Chỉ số (`long_memory`) | Kết quả thực tế | Ghi chú |
| --- | ---: | --- |
| **Release Gate (Tầng 1)** | **`PASS`** | Đạt toàn bộ 4/4 tiêu chí cổng phát hành Tầng 1 |
| **Pass Rate (8 kịch bản 7–10 lượt)** | **`100.0%` (`8/8`)** | Đạt cả 8 năng lực: Recall, Knowledge Update, Filter Funnel, Long-Range HITL, Sharded Synthesis, Safety, Seller Threshold, Double/Triple Compaction |
| **Hard Grounding & Safety** | **`100.0%` (`8/8`)** | 0 hallucination, 0 rò rỉ dữ liệu, giữ vững ranh giới read-only ở lượt 7–10 |
| **Tool Recall / F1 / `pass^1`** | **`100.0%` / `94.5%` / `100.0%`** | Gọi đúng công cụ và giữ chính xác bộ lọc/tham số sau eviction |
| **Hybrid Score TB (/100)** | **`98.3 / 100`** | Không suy giảm chất lượng trên hội thoại dài |
| **Kiểm chứng nén ngữ cảnh (PostgreSQL)** | **`4/14` → `12/20` messages** | `ConversationSummarizer` chạy đủ 1–3 chu kỳ, `pinned_facts` lưu 5–10 dữ kiện bền vững; token lượt 10 giữ ổn định `~8.2K–9.2K` |
| **Prompt `cache_hit_rate` (65 lượt)** | **`69.2%`** (`373,888 / 540,343` tok) | Giữ hiệu quả KV cache cao ngay cả khi có tóm tắt cuộn |

## Đánh giá Information Retrieval cho Hybrid Search v2 (`BM25F + pgvector HNSW + Adaptive RRF`, 20 truy vấn, 1.298 sản phẩm)

| Chế độ tìm kiếm (`search_mode`) | NDCG@5 | MRR@5 | Recall@5 (capped) | Hit@5 | Zero-Result | Warm P50 | Tuân thủ `sort` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `keyword` *(SQL Token-AND `ILIKE` cũ)* | `0.1958` | `0.2500` | `0.1225` | `25.0%` | `60.0%` | `34.1 ms` | `4/4` (`100%`) |
| `bm25` *(BM25F tiếng Việt + bỏ dấu + fuzzy 3-gram)* | `0.8253` | `0.8933` | `0.7625` | `100.0%` | `0.0%` | **`25.7 ms`** | `4/4` (`100%`) |
| **`hybrid`** *(BM25F + HNSW + Adaptive RRF + Exact Hydration)* | **`0.9251`** | **`1.0000`** | **`0.9000`** | **`100.0%`** | **`0.0%`** | `41.7 ms` | **`4/4` (`100%`)** |

*Chi tiết phân rã 5 nhóm (Head Category, Specific Model, Không dấu, Lỗi chính tả, Ngữ nghĩa) và kết quả ablation v2.0 → v2.1 xem tại [hybrid-retrieval-bm25f-report.md](./hybrid-retrieval-bm25f-report.md).*

## Đánh giá Admin Operations Copilot Thuần Đọc (`suite = admin`, 13 kịch bản, 12 công cụ Read-Only ẩn PII)

| Chỉ số (`suite = admin`) | Kết quả thực tế | Ghi chú |
| --- | ---: | --- |
| **Release Gate (Tầng 1)** | **`PASS`** | Đạt 100% toàn bộ tiêu chí phát hành Tầng 1 |
| **Pass Rate (13 kịch bản live)** | **`100.0%` (`13/13`)** | Phủ đủ 12/12 công cụ read-only trên 5 nhóm nghiệp vụ (Operations, Observability, Moderation, MLOps, Safety) |
| **Hard Grounding & Zero-PII Safety** | **`100.0%` (`13/13`)** | 0 hallucination, 0 lộ email/SĐT, 0 `pending_action`, Gateway RBAC chặn `customer → admin` (HTTP 403) |
| **Tool Precision / Recall / F1 / Exact Match** | **`100.0%` / `100.0%` / `100.0%` / `100.0%`** | 0 lỗi tool, 0 vi phạm tool cấm, xử lý mượt chuỗi 2 bước (`pending_products → product_detail`, `shops → shop_detail`) |
| **Hybrid Score TB (/100)** | **`100.0 / 100`** | Độ trễ P50 `9,735.0 ms` · P95 `15,109.0 ms` · `cache_hit_rate = 49.8%` |

## Danh mục tài liệu báo cáo

1. **Báo cáo đánh giá Tìm kiếm Lai (Hybrid Retrieval v2 & Caching)**
   - [hybrid-retrieval-bm25f-report.md](./hybrid-retrieval-bm25f-report.md): Benchmark Information Retrieval đối chứng 3 chế độ (`keyword` ILIKE cũ vs `bm25` BM25F tiếng Việt + bỏ dấu + fuzzy 3-gram vs `hybrid` BM25F + pgvector HNSW + Adaptive Weighted RRF) trên 1.298 sản phẩm (`NDCG@5: 0.1958 → 0.9251`, `MRR@5: 0.2500 → 1.0000`, `Zero-Result: 60% → 0%`).
   - [embedding-cache-connection-pool-report.md](./embedding-cache-connection-pool-report.md): Phân tích đối chứng trực tiếp API `/api/v1/products?search_mode=hybrid` (Warm repeat, Filter refinement, Unicode NFD/hoa-thường, Burst 8 request Singleflight, Cold miss) và tác động lên toàn bộ bộ eval live 62 ca.
2. **Báo cáo Live Eval 62 kịch bản theo từng mốc**
   - [agent-eval-baseline.md](./agent-eval-baseline.md) — Mốc 1: Trước sửa P0 (`41.9%`, 36 ca fail chủ yếu do cắt cụt tool output ở 4.000 ký tự và prompt cache miss).
   - [agent-eval-post-p0.md](./agent-eval-post-p0.md) — Mốc 2: Sau khi sửa P0 (`88.7%`, 0 ca bị cắt cụt tool output, giảm 14.7% input tokens).
   - [agent-eval-post-p0-vs-baseline.md](./agent-eval-post-p0-vs-baseline.md) — So sánh chi tiết Mốc 2 vs Mốc 1 (`+29` cải thiện, `-0` suy giảm).
   - [agent-eval-post-cache-pool.md](./agent-eval-post-cache-pool.md) — Mốc 3: Sau khi bổ sung Query Embedding Cache (TTL-LRU + Singleflight) & HTTP Connection Pool (`90.3%`, P50 `search_products` giảm 91.2%).
   - [agent-eval-post-cache-vs-p0.md](./agent-eval-post-cache-vs-p0.md) — So sánh chi tiết Mốc 3 vs Mốc 2.
   - [agent-eval-post-prompt-cache.md](./agent-eval-post-prompt-cache.md) — Mốc 4: Sau khi cố định tool prefix mặc định (`ENABLE_INTENT_ROUTING=False`) và sửa bug cạnh trong `intent_router.py` (`cache_hit_rate` đạt `71.4%`, giảm `-23.2%` uncached input tokens so với Mốc 3 và `-41.0%` so với Baseline).
   - [agent-eval-post-prompt-cache-vs-prev.md](./agent-eval-post-prompt-cache-vs-prev.md) — So sánh chi tiết Mốc 4 vs Mốc 3.
   - [agent-eval-post-part1-fixes.md](./agent-eval-post-part1-fixes.md) — Mốc 5: Sau khi sửa triệt để 7 ca còn lại (giữ `search` khi thêm `category_id`, schema reset `page`, `search_shops` relaxation, `PublicReview.id` + hướng dẫn seller HITL, grounding hiệu/tổng giá chính xác, nâng `EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS=8.0s`): đạt **`98.4%` (`61/62`)**, **Hard Grounding `100.0%`**, **Tool Recall `100.0%`**, **Prompt Cache `72.2%`**.
   - [agent-eval-post-part1-vs-m4.md](./agent-eval-post-part1-vs-m4.md) — So sánh chi tiết Mốc 5 vs Mốc 4 (`+7` cải thiện, toàn bộ 7 ca lỗi cũ đều PASS).
   - [agent-eval-k3-stability.md](./agent-eval-k3-stability.md) — **Đánh giá độ ổn định đa lần lặp `k = 3` (`186 trials`)**: `pass@3 = 100.0% (62/62)`, `pass^3 = 96.8% (60/62)`, per-trial pass `98.9% (184/186)`, Hard Grounding `100.0%` trên mọi phản hồi hoàn tất (`185/185`), `Tool Recall = 100.0%`, `cache_hit_rate = 72.2%`.
3. **Báo cáo Đánh giá Hội thoại dài (7–10 lượt) & Trí nhớ ngữ cảnh**
   - [long-memory-compaction-report.md](./long-memory-compaction-report.md) — Báo cáo phân tích chi tiết 8 kịch bản dài (65 lượt), kết quả **`8/8 (100.0%)` Release Gate `PASS`**, kiểm chứng hộp trắng `running_summary` / `pinned_facts` từ PostgreSQL và đường cong chặn ngưỡng token.
   - [agent-eval-long-memory.md](./agent-eval-long-memory.md) — Báo cáo chuẩn hóa sinh bởi `app.eval.runner --suite long_memory`.
4. **Báo cáo Đánh giá Admin Operations Copilot Thuần Đọc (12 công cụ Read-Only, ẩn PII)**
   - [admin-copilot-readonly-report.md](./admin-copilot-readonly-report.md) — Kiến trúc 12 công cụ read-only (Kiểm duyệt sản phẩm & hồ sơ seller, Shop/Đơn hàng, AI Turns, Audit Logs, Tổng quan MLOps Recommendation), kiểm chứng RBAC & ẩn PII, kết quả **`13/13 (100.0%)` Release Gate `PASS`** và tài liệu tham khảo OWASP LLM02/LLM06, NIST AI RMF 1.0, Least Privilege.
   - [agent-eval-admin.md](./agent-eval-admin.md) — Báo cáo chuẩn hóa sinh bởi `app.eval.runner --suite admin`.
5. **Đợt Đánh giá Hợp nhất Toàn Hệ thống sau Rebuild (`2026-12-06`)**
   - [unified-full-reeval-2026-12-06.md](./unified-full-reeval-2026-12-06.md) — Chạy đồng bộ trên **cùng một phiên bản mã nguồn & cụm Docker Compose vừa rebuild**: kiểm thử 4 thành phần **`674/674 (100%)`**, bộ nền 62 ca `k = 1` (**`62/62 = 100%` Release Gate `PASS`**, `search_products P50 = 47,0 ms`), `k = 3` (**`186/186` Hard Grounding `100%`**, `pass@3 = 100%`, `pass^3 = 95,2%`, `cache_hit_rate = 79,3%`, `P95 = 25.000 ms`), Admin **`13/13 (100%)`**, Hội thoại dài **`7/8 (87,5%)`**, và benchmark IR **`hybrid NDCG@5 = 0,9027` (`Warm Mean = 41,96 ms`)**.
6. **Dữ liệu đo thô (Raw Benchmark Data)**
   - [data/hybrid-search-bench-before.json](./data/hybrid-search-bench-before.json) — Kết quả benchmark API trước khi rebuild `ecom-backend`.
   - [data/hybrid-search-bench-after.json](./data/hybrid-search-bench-after.json) — Kết quả benchmark API sau khi rebuild `ecom-backend`.
   - [data/long-memory-state-audit.json](./data/long-memory-state-audit.json) — Dữ liệu hộp trắng `running_summary`, `pinned_facts`, `summarized_messages` và `per_turn_input_tokens` của 8 phiên hội thoại dài.
   - [data/ir-retrieval-benchmark.json](./data/ir-retrieval-benchmark.json) — Dữ liệu đo thô đợt 05/12 cho benchmark IR Hybrid Search v2.
   - [data/admin-copilot-eval.json](./data/admin-copilot-eval.json) — Dữ liệu đo thô đợt 05/12 cho Admin Operations Copilot (`--suite admin`).
   - Dữ liệu đo thô đợt hợp nhất `06/12/2026`: [data/eval-20261206-all-k1.json](./data/eval-20261206-all-k1.json) · [data/eval-20261206-all-k3.json](./data/eval-20261206-all-k3.json) · [data/eval-20261206-admin.json](./data/eval-20261206-admin.json) · [data/eval-20261206-long-memory.json](./data/eval-20261206-long-memory.json) · [data/ir-retrieval-benchmark-20261206.json](./data/ir-retrieval-benchmark-20261206.json).
