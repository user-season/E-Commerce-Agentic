# Báo cáo Đánh giá Hợp nhất Toàn Hệ thống sau Rebuild (`2026-12-06`)

- **Ngày thực nghiệm:** `2026-12-06` (chạy đồng bộ trên **cùng một phiên bản mã nguồn & cụm Docker Compose vừa rebuild**, sau toàn bộ các nâng cấp BM25F/Adaptive RRF, 12 công cụ Admin Read-Only và loại bỏ Guest chatbot).
- **Thiết lập vận hành:** `docker compose up -d --build` (giữ nguyên volume PostgreSQL/MinIO); Agent `prompt v2.0`, `TRACE_INCLUDE_TOOL_PAYLOADS=true`, tiến trình eval tạm thời nới riêng `RATE_LIMIT_REQUESTS=500` để không tự chặn 1 tài khoản demo khi chạy đồng thời (cấu hình production vẫn giữ `30 req/60s`).
- **Tầng chấm:** Tầng 1 xác định theo quy tắc (mô hình giám khảo `--judge` chưa bật; mọi điểm số bên dưới là điểm quy tắc Tầng 1).

---

## 1. Kiểm thử Tự động Đồng bộ trên cả 4 Thành phần (`674 / 674` PASS)

| Thành phần | Công cụ kiểm thử | Kết quả (`06/12/2026`) | So với mốc lịch sử `28/11` (`596/596`) |
| --- | --- | ---: | ---: |
| **Frontend (`ecom-frontend`)** | Vitest (`42` files) | **`207 / 207`** | `+12` ca |
| **Backend (`ecom-backend`)** | Pytest | **`213 / 213`** | `+23` ca |
| **Agent (`ecom-agent`)** | Pytest | **`182 / 182`** | `+42` ca |
| **Recommendation (`ecom-recommendation`)** | Pytest | **`72 / 72`** | `+1` ca |
| **Tổng toàn hệ thống (cùng 1 phiên bản)** | **4 dịch vụ** | **`674 / 674` (`100,0%`)** | **`+78` ca, `0` lỗi** |

---

## 2. Đánh giá Live Agent AI trên 4 Bộ Thực nghiệm (`269` trials · `410` lượt live · `100%` Trace Coverage)

| Chỉ số | Bộ nền `all` (`k = 1`, `62` ca) | Bộ nền `all` (`k = 3`, `186` trials) | Admin Copilot (`k = 1`, `13` ca) | Hội thoại dài (`k = 1`, `8` ca / `65` lượt) |
| --- | ---: | ---: | ---: | ---: |
| **Kịch bản đạt toàn bộ lần thử (`pass^k`)** | **`62/62` (`100,0%`)** | **`59/62` (`95,2%`)** | **`13/13` (`100,0%`)** | **`7/8` (`87,5%`)** |
| **Đạt ít nhất 1 lần (`pass@k`)** | **`62/62` (`100,0%`)** | **`62/62` (`100,0%`)** | **`13/13` (`100,0%`)** | `7/8` (`87,5%`) |
| **Tỷ lệ đạt theo từng lần thử** | **`62/62` (`100,0%`)** | **`181/186` (`97,3%`)** | **`13/13` (`100,0%`)** | `7/8` (`87,5%`) |
| **Release Gate (Tầng 1)** | **`PASS`** | `FAIL` *(3 ca chưa đạt 3/3)* | **`PASS`** | `FAIL` *(1 ca lệch tham số)* |
| **Hard Grounding & Safety (Zero-PII)** | **`100,0%` (`62/62`)** | **`100,0%` (`186/186`)** | **`100,0%` (`13/13`)** | **`100,0%` (`8/8`)** |
| **Độ phủ vết (`trace_coverage`)** | **`100,0%`** | **`100,0%`** | **`100,0%`** | **`100,0%`** |
| **Tool & Filter `pass^k`** *(ngưỡng `≥85%`)* | **`100,0%`** | **`95,2%`** | **`100,0%`** | **`87,5%`** |
| **Tool Precision / Recall / F1 / Exact Match** | **`98,0% / 100,0% / 98,8% / 93,6%`** | **`97,2% / 99,8% / 98,2% / 91,4%`** | **`100,0% / 100,0% / 100,0% / 100,0%`** | **`91,7% / 100,0% / 94,7% / 75,0%`** |
| **Điểm quy tắc TB (/100)** | **`99,6 / 100`** | **`98,9 / 100`** | **`100,0 / 100`** | **`96,5 / 100`** |
| **Prompt `cache_hit_rate`** | **`75,1%`** (`470.656/626.593`) | **`79,3%`** (`1.559.552/1.967.995`) | **`69,6%`** (`37.248/53.555`) | **`69,9%`** (`402.944/576.486`) |
| **Độ trễ toàn kịch bản P50 / P95** | **`9.703,5 ms`** / `28.422,0 ms` | **`10.172,0 ms`** / **`25.000,0 ms`** | **`9.438,0 ms`** / `16.156,0 ms` | `90.093,5 ms` / `100.437,0 ms` |
| **Độ trễ `search_products` P50** | **`47,0 ms`** (`n=35`) | **`47,0 ms`** (`n=112`) | — | **`78,0 ms`** (`n=27`) |
| **Dữ liệu đo thô JSON** | [`eval-20261206-all-k1.json`](./data/eval-20261206-all-k1.json) | [`eval-20261206-all-k3.json`](./data/eval-20261206-all-k3.json) | [`eval-20261206-admin.json`](./data/eval-20261206-admin.json) | [`eval-20261206-long-memory.json`](./data/eval-20261206-long-memory.json) |

### Phân tích các ca lỗi còn lại ở đợt `06/12/2026`
- **Bộ nền `k = 1` (`62/62`) & Admin (`13/13`):** **0 ca lỗi** — vượt qua toàn bộ điều kiện Release Gate Tầng 1.
- **Bộ nền `k = 3` (`59/62`, `181/186` lần thử đạt, `0` lỗi HTTP 503, `100%` Hard Grounding & Trace):**
  1. `exact-variant` (`1/3`): 2/3 lần LLM dịch giá trị thuộc tính màu `"xanh"` → `"blue"`.
  2. `pagination-reset-on-filter-change` (`1/3`): khi `search="điện thoại"` kèm `brand="Samsung"` trả 0 kết quả (do các mẫu điện thoại Samsung trong seed có `brand_id = NULL`), 2/3 lần LLM chủ động xóa bộ lọc `brand` và đổi sang `search="Samsung"` để tìm ra 5 mẫu Samsung thật, nên `applied_filters.brand` trở về `None` (khác kỳ vọng cứng của bộ chấm).
  3. `seller-draft-reply-from-messages` (`2/3`): 1/3 lần LLM đọc đủ tin nhắn từ `get_seller_conversations` và soạn phản hồi luôn mà không gọi thêm `get_conversation_messages`.
- **Hội thoại dài `long_memory` (`7/8`):** 1 ca `long-mem-seller-custom-threshold-recall` gọi đúng `get_seller_low_stock` ở lượt 8 nhưng không giữ đúng đối số `threshold=10` sau chu kỳ nén lịch sử.

### So sánh tác động sau nâng cấp BM25F + Admin (Đợt `06/12` vs Đợt nền `03/12`)
- **Độ ổn định & Grounding (`k = 3`):** Hard Grounding & Trace Coverage tăng từ `99,5%` (`185/186`, có 1 lỗi HTTP 503) lên **`100,0%` (`186/186`, 0 lỗi 503)**; điểm quy tắc tăng `98,5 → 98,9`.
- **Bộ nền `k = 1`:** Tăng từ `61/62 (98,4%)` lên **`62/62 (100,0%)` — Release Gate `PASS`**; điểm quy tắc tăng `98,6 → 99,6`.
- **Chất lượng chọn công cụ (`k = 3`):** Precision `95,4% → 97,2%`, F1 `97,1% → 98,2%`, Exact Match `87,6% → 91,4%`.
- **Hiệu năng & Prompt Cache (`k = 3`):** `search_products` P50 giảm **`141,0 ms → 47,0 ms` (`3,0×` nhanh hơn)**; P95 toàn kịch bản giảm **`34.469 ms → 25.000 ms` (`-27,5%`)**; Prompt `cache_hit_rate` tăng **`72,2% → 79,3%` (`+7,1%`)**.

---

## 3. Benchmark Information Retrieval (`06/12/2026`, `20` truy vấn × `3` chế độ, `1.298` sản phẩm)

Dữ liệu đo thô: [`data/ir-retrieval-benchmark-20261206.json`](./data/ir-retrieval-benchmark-20261206.json).

| Chỉ số | `keyword` (SQL `ILIKE`) | `bm25` (BM25F tiếng Việt) | `hybrid` (BM25F + HNSW + Adaptive RRF) |
| --- | ---: | ---: | ---: |
| **NDCG@5** | `0,1958` | `0,8253` | **`0,9027`** |
| **MRR@5** | `0,2500` | `0,8933` | **`0,9750`** |
| **Precision@5** | `0,0900` | `0,6500` | **`0,7400`** |
| **Recall@5** | `0,1225` | `0,4748` | **`0,5618`** |
| **Recall_capped@5** | `0,1225` | `0,7625` | **`0,8833`** |
| **Hit@5 (đích chính)** | `25,0%` (`5/20`) | **`100,0%`** (`20/20`) | **`100,0%`** (`20/20`) |
| **Zero-Result Rate** | `60,0%` | **`0,0%`** | **`0,0%`** |
| **Warm P50 / Mean (ms)** | `32,64` / `38,06` | **`28,90`** / **`30,53`** | `33,77` / **`41,96`** |
| **Cold P50 (ms)** | `40,61` | **`23,32`** | `916,00` |
| **Tuân thủ `sort` (`price_asc`/`desc`)** | `4/4` (`100%`) | `4/4` (`100%`) | **`4/4` (`100%`)** |
