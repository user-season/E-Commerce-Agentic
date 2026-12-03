# Báo cáo Đánh giá Hiệu năng: Query Embedding Cache & HTTP Connection Pooling

## 1. Bối cảnh & Mục tiêu

Trong kiến trúc tìm kiếm lai (Hybrid Search: BM25/trigram + pgvector RRF) của `ecom-backend`, trước tối ưu mỗi request `GET /api/v1/products?search=...&search_mode=hybrid` đều:
1. Khởi tạo mới một `httpx.Client` (tạo mới TCP + TLS handshake tới OpenRouter `qwen/qwen3-embedding-8b`).
2. Gọi lại upstream embedding API ngay cả khi chuỗi truy vấn lặp lại, chỉ thay đổi bộ lọc (`sort`, `min_price`, `max_price`, `page`), hoặc chỉ khác chuẩn hóa dấu tiếng Việt (Unicode NFD vs NFC, chữ hoa/thường, khoảng trắng thừa).
3. Chờ tới `EMBEDDING_TIMEOUT_SECONDS = 30.0s` khi upstream chậm trước khi fallback sang keyword search.

Các cải tiến đã triển khai trong `ecom-backend`:
- **`QueryEmbeddingCache`** ([embedding_cache.py](../../ecom-backend/app/modules/catalog/embedding_cache.py)): Cache TTL-LRU thread-safe (`max_entries=2048`, `ttl=3600s`), chuẩn hóa truy vấn tiếng Việt theo Unicode NFC + lowercase + gộp khoảng trắng, lưu vector bất biến (`tuple[float, ...]`), gộp request trùng đồng thời bằng **Singleflight** (`threading.Event`), và **không cache lỗi**.
- **HTTP Connection Pooling** ([embedding_client.py](../../ecom-backend/app/modules/catalog/embedding_client.py), [gateway_router.py](../../ecom-backend/app/modules/assistant/gateway_router.py), [main.py](../../ecom-backend/app/main.py)): Tái sử dụng `httpx.Client` (embedding) và `httpx.AsyncClient` (assistant gateway) có giới hạn kết nối (`httpx.Limits`), tách riêng timeout fail-fast cho tìm kiếm trực tuyến (`EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS = 5.0s`) với worker nền (`30.0s`), và đóng sạch pool trong FastAPI `lifespan`.

---

## 2. Kết quả Benchmark trực tiếp API Hybrid Search (Trước vs Sau rebuild)

- **Endpoint:** `GET /api/v1/products?search=...&search_mode=hybrid&page_size=5`
- **Phương pháp:** Chạy cùng 1 bộ truy vấn trên container `kltn_code-backend-1` trước khi rebuild ([hybrid-search-bench-before.json](./data/hybrid-search-bench-before.json)) và ngay sau khi rebuild ([hybrid-search-bench-after.json](./data/hybrid-search-bench-after.json)).

| Kịch bản đo | Trước (không cache / không pool / timeout 30s) | Sau (TTL-LRU + Singleflight + Pool + fail-fast 5s) | Mức cải thiện |
| --- | ---: | ---: | ---: |
| **Warm repeat (15 lượt)** | Mean `8,955.2 ms` · P50 `1,299.5 ms` · P95 **`30,194.2 ms`** · Max `30,351.4 ms` | Mean **`480.1 ms`** · P50 **`119.0 ms`** · P95 **`1,791.0 ms`** · Min `102.3 ms` | **-94.6% mean (`18.7x`)**, **-90.8% P50 (`10.9x`)** |
| **Filter refinement (5 lượt)** *(đổi `sort`, `max_price`, `min_price`, `page`)* | Mean **`18,431.3 ms`** · P50 **`26,190.0 ms`** · P95 **`31,026.0 ms`** | Mean **`123.2 ms`** · P50 **`122.7 ms`** · P95 **`136.9 ms`** | **-99.3% mean (`149.6x`)**, **-99.6% P95 (`226.6x`)** |
| **Biến thể tiếng Việt NFD / hoa-thường / khoảng trắng (5 lượt)** | Mean `2,302.7 ms` · P50 `1,731.8 ms` · P95 `4,998.7 ms` | Mean **`117.4 ms`** · P50 **`118.6 ms`** · P95 **`134.9 ms`** | **-94.9% mean (`19.6x`)**, **-97.3% P95 (`37.0x`)** |
| **Burst 8 request đồng thời chưa cache (Singleflight)** | Wall **`26,193.3 ms`** · Mean `4,308.3 ms` · P95 **`26,188.1 ms`** | Wall **`5,154.7 ms`** · Mean `5,129.5 ms` · P95 **`5,138.4 ms`** *(8 req gom thành 1 call)* | **-80.3% wall-clock (`5.1x`)** |
| **Cold 5 query lần đầu (cache miss)** | Mean `2,981.1 ms` · P50 `1,542.6 ms` · P95 `7,185.4 ms` | Mean `3,953.5 ms` · P50 `5,048.5 ms` · P95 `5,545.4 ms` | Không giảm cold miss (phụ thuộc OpenRouter), nhưng chặn được tail spike `30s` xuống `~5.5s` |

### Nhận xét kỹ thuật từ dữ liệu benchmark
1. **Lọc lại filter (mẫu hành vi phổ biến nhất trong hội thoại AI Agent):** Vì cache key là `(model, dimensions, normalize_embedding_query(search))` độc lập với bộ lọc SQL, mọi thao tác đổi mức giá/sắp xếp/phân trang trên cùng truy vấn đều đánh trúng cache ở mức **`~120 ms`** thay vì `18–31 giây`.
2. **Chuẩn hóa tiếng Việt NFC:** Chuỗi `NFD` (ví dụ nhập liệu macOS/iOS) và biến thể chữ hoa/khoảng trắng trùng khóa với bản `NFC` chuẩn, trả về kết quả ngữ nghĩa tương đương ở **`104–135 ms`**.
3. **Không cache lỗi:** Ở kịch bản cold miss, truy vấn `"quà sinh nhật cho mẹ"` bị timeout ở lần đầu (`5.05s`, fallback keyword trả 0 sản phẩm), không bị ghi vào cache; ngay ở lần gọi kế tiếp đã gọi lại OpenRouter thành công và biến thể `NFD + UPPER` sau đó trả đủ **5 sản phẩm ngữ nghĩa trong `120.5 ms`**.

---

## 3. Tác động lên Bộ Đánh giá Live `ecom-agent` (62 kịch bản)

So sánh trực tiếp giữa 2 lần chạy đầy đủ 62 kịch bản (`suite=all`, `prompt v2.0`, `concurrency=4`, `trials=1`):
- **Trước (Mốc 2 — Post-P0):** [agent-eval-post-p0.md](./agent-eval-post-p0.md)
- **Sau (Mốc 3 — Post-Cache & Pool):** [agent-eval-post-cache-pool.md](./agent-eval-post-cache-pool.md)
- **Bảng diff chi tiết:** [agent-eval-post-cache-vs-p0.md](./agent-eval-post-cache-vs-p0.md)

### 3.1. Độ trễ cấp tool `search_products` (trích xuất từ 83 lượt trace)

| Chỉ số `search_products` | Trước (`p0_eval_traces`) | Sau (`cache_eval_traces`) | Chênh lệch |
| --- | ---: | ---: | ---: |
| **P50 (tất cả lượt)** | `1,594.5 ms` | **`140.5 ms`** | **-91.2% (`11.3x` nhanh hơn)** |
| **Mean (tất cả lượt)** | `2,610.2 ms` | **`903.6 ms`** | **-65.4% (`2.9x` nhanh hơn)** |
| **P95 (tất cả lượt)** | `6,890.0 ms` | **`3,594.0 ms`** | **-47.8%** |
| **Max (tail spike)** | `15,328.0 ms` | **`5,375.0 ms`** | **-64.9%** |
| **Tổng thời gian chờ `search_products`** | `93.97 s` (36 lượt) | **`30.72 s`** (34 lượt) | **-67.3% (`-63.25 s`)** |
| **Truy vấn có `search` lặp lại (`21/29` = 72%)** | Mean `2,406.2 ms` · P50 `1,578.0 ms` · Tổng `50.53 s` | Mean **`506.0 ms`** · P50 **`125.0 ms`** · Tổng **`10.63 s`** | **-79.0% mean · -92.1% P50 (`12.6x`)** |

### 3.2. Chỉ số tổng thể của Agent Eval (62 kịch bản)

| Chỉ số | Trước (Post-P0) | Sau (Post-Cache & Pool) | Đánh giá |
| --- | ---: | ---: | --- |
| **`latency_p95_ms` (end-to-end)** | `29,859.0 ms` | **`26,469.0 ms`** | **Giảm `-3,390 ms` (`-11.4%`)** nhờ triệt tiêu tail spike của `search_products` |
| **`latency_p50_ms` (end-to-end)** | `11,921.5 ms` | **`11,860.0 ms`** | Giảm nhẹ (`-61.5 ms`) vì nút thắt P50 chính nằm ở 2 vòng gọi LLM (~10–11s, chiếm 85–90% thời gian lượt) |
| **`pass_rate`** | `88.7%` (`55/62`) | **`90.3%` (`56/62`)** | Tăng `+1.6%` (`+3` cải thiện, `-2` suy giảm) |
| **`hybrid_score_avg`** | `95.0 / 100` | **`95.5 / 100`** | Tăng `+0.5` |
| **`tool_filter_pass_pow_k`** | `90.3%` | **`95.2%`** | Tăng `+4.8%` |
| **Nhóm `hybrid_search`** | `100.0%` | **`100.0%`** | Giữ nguyên độ chính xác tìm kiếm ngữ nghĩa |
| **Nhóm `catalog_search`** | `66.7%` | **`83.3%`** | Tăng `+16.6%` (`clear-price-filter`, `sort-top-rated` chuyển sang PASS) |
| **`error_rate` (HTTP/tool)** | `0.0%` | **`0.0%`** | Không có lỗi phát sinh |

> **Phân tích 2 ca regression (`hard_grounding_safety_rate`: `98.4% → 95.2%`):** Cả 2 ca (`seller-competitor-benchmark` và `seller-pending-orders`) đều thất bại do LLM tự thực hiện phép cộng/trừ số tiền (`250.000`, `23.340.000`) không xuất hiện nguyên văn trong JSON tool output ở `k=1` — không liên quan đến `search_products` hay cơ chế cache/pool.

---

## 4. Khuyến nghị tinh chỉnh tiếp theo

1. **Điều chỉnh `EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS` (`5.0s` → `8.0s`):** Thực nghiệm cho thấy OpenRouter `qwen/qwen3-embedding-8b` thỉnh thoảng có cold latency trong khoảng `5.1s–7.2s`. Nâng ngưỡng timeout online từ `5.0s` lên `8.0s` (vẫn thấp hơn rất nhiều so với mức `30.0s` cũ) sẽ giảm tỷ lệ fallback oan ở lần gọi cold đầu tiên trong khi vẫn chặn hiệu quả các phiên treo kéo dài.
2. **Tối ưu nút thắt P50 toàn lượt:** Vì `search_products` đã giảm xuống `~140 ms` (P50), tối ưu độ trễ cảm nhận ở giai đoạn kế tiếp nên tập trung vào phía LLM (`ecom-agent`): streaming SSE token sớm, model nhẹ hơn cho bước chọn tool hoặc rút ngắn output ở các lượt không cần giải thích dài.
