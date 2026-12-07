# Báo cáo Đánh giá Toàn diện Hệ thống NAOH Shop (Tổng hợp Đối chứng theo Phương pháp)

Tài liệu này là **bản kết quả hợp nhất duy nhất** phục vụ trực tiếp cho **Chương 7 (Thực nghiệm và Đánh giá)** của khóa luận. Toàn bộ số liệu cốt lõi được thực thi đồng bộ trên cùng một phiên bản hệ thống đã build lại (4 dịch vụ ứng dụng + 2 worker nền + PostgreSQL/`pgvector` + MinIO), sử dụng **cùng chuẩn lặp `k = 3`** và **cơ chế chấm 2 tầng** (Tầng 1 kiểm tra quy tắc xác định + Tầng 2 **Cross-Model LLM-as-a-Judge** dùng mô hình khác với Agent để tránh thiên kiến tự chấm). Các phương pháp trước tối ưu được đặt cạnh phương pháp hiện tại để đối chứng trực tiếp hiệu quả của từng cải tiến.

---

## 1. Thiết lập Thực nghiệm Tổng thể

- **Kiến trúc kiểm thử:** 4 dịch vụ (`ecom-frontend`, `ecom-backend`, `ecom-agent`, `ecom-recommendation`), PostgreSQL + `pgvector` (chỉ mục HNSW `m=16, ef_construction=64`, vector `1536` chiều từ `qwen/qwen3-embedding-8b`) trên danh mục công khai **`1.298` sản phẩm** (`1.307/1.307` sản phẩm đã duyệt có embedding).
- **Thiết lập đánh giá Agent AI:**
  - Mô hình Agent: `cx/gpt-5.6-luna` (`prompt v2.0`, `TRACE_INCLUDE_TOOL_PAYLOADS=true`).
  - Mô hình Giám khảo (Tầng 2, khác mô hình Agent): **`cx/gpt-6-sol`** (`LIVE_JUDGE_MAX_EVIDENCE_CHARS = 96.000`, chấm độc lập 3 trục `Faithfulness`, `Relevance & Helpfulness`, `Policy & Tone` trên thang `1–5` kèm `verdict ∈ {pass, fail}`).
  - Quy mô đồng bộ toàn hệ thống: **`83` kịch bản × `k = 3` lần lặp = `249` lượt thử (`481` lượt hội thoại thực)** phủ đủ **3 vai trò** (`Khách hàng`, `Người bán`, `Quản trị viên`) và **3 bộ kiểm thử**:
    1. **Bộ nền Khách hàng & Người bán (`all`):** `62` kịch bản (`40` Khách hàng + `22` Người bán) × `3` = `186` lượt thử (`249` lượt).
    2. **Bộ Admin Operations Copilot thuần đọc (`admin`):** `13` kịch bản phủ đủ `12/12` công cụ read-only ẩn PII × `3` = `39` lượt thử (`39` lượt).
    3. **Bộ Hội thoại dài & Nén ngữ cảnh (`long_memory`):** `8` kịch bản (`7` Khách hàng + `1` Người bán, mỗi kịch bản `7–10` lượt nhằm kích hoạt 1–3 chu kỳ `ConversationSummarizer` và `HistoryCompactorMiddleware`) × `3` = `24` lượt thử (`193` lượt trace hoàn tất).
  - Trong tiến trình benchmark tập trung trên 1 tài khoản demo, biến môi trường giới hạn tần suất riêng của tiến trình eval được nới lên `500 req/60s` để không tự kích hoạt HTTP 429; cấu hình vận hành chính thức vẫn giữ nguyên `30 req/60s`.
- **Dữ liệu đo thô lưu trữ:**
  - [`data/final-eval-all-k3-judge.json`](./data/final-eval-all-k3-judge.json)
  - [`data/final-eval-admin-k3-judge.json`](./data/final-eval-admin-k3-judge.json)
  - [`data/final-eval-long-memory-k3-judge.json`](./data/final-eval-long-memory-k3-judge.json)
  - [`data/final-ir-retrieval-benchmark.json`](./data/final-ir-retrieval-benchmark.json)

---

## 2. Kiểm thử Phần mềm Tự động trên 4 Dịch vụ

So sánh quy mô và độ bao phủ kiểm thử tự động giữa **cấu hình nền ban đầu** (trước khi bổ sung BM25F, Adaptive RRF, Admin Copilot và dọn luồng khách vãng lai) với **phiên bản hoàn thiện hiện tại**:

| Thành phần hệ thống | Công cụ kiểm thử | Phiên bản nền ban đầu | Phiên bản hoàn thiện hiện tại | Thay đổi |
| --- | --- | ---: | ---: | ---: |
| **Frontend (`ecom-frontend`)** | Vitest (`42` tệp kiểm thử) | `195 / 195` (`100%`) | **`207 / 207` (`100%`)** | `+12` ca |
| **Commerce Backend (`ecom-backend`)** | Pytest | `190 / 190` (`100%`) | **`213 / 213` (`100%`)** | `+23` ca |
| **AI Agent Service (`ecom-agent`)** | Pytest | `140 / 140` (`100%`) | **`182 / 182` (`100%`)** | `+42` ca |
| **Recommendation (`ecom-recommendation`)** | Pytest | `71 / 71` (`100%`) | **`72 / 72` (`100%`)** | `+1` ca |
| **Tổng toàn hệ thống (4 dịch vụ)** | **Vitest + Pytest** | **`596 / 596` (`100%`)** | **`674 / 674` (`100%`)** | **`+78` ca, `0` lỗi** |

Các bộ kiểm thử mới bao phủ trực tiếp các cơ chế cốt lõi: chuẩn hóa tiếng Việt/BM25F/fuzzy 3-gram và Adaptive Weighted RRF trong `ecom-backend`, phân quyền RBAC chặn `customer → mode=admin` (HTTP 403), 12 công cụ Admin read-only ẩn trường PII nhạy cảm, và bộ kiểm thử khung chấm điểm 2 tầng của `ecom-agent`.

---

## 3. Đánh giá Toàn diện AI Agent (`k = 3`, Tầng 1 Quy tắc + Tầng 2 Cross-Model Judge)

### 3.1. Bảng kết quả hợp nhất trên toàn bộ 3 bộ thực nghiệm (`83` kịch bản / `249` lượt thử)

| Chỉ số đánh giá | Khách hàng & Người bán (`62` ca · `186` trials) | Admin Copilot (`13` ca · `39` trials) | Hội thoại dài (`8` ca · `24` trials) | **Tổng toàn hệ thống (`83` ca · `249` trials)** |
| --- | ---: | ---: | ---: | ---: |
| **Tổng lượt hội thoại ghi vết (`trace_turns`)** | `249` | `39` | `193` *(1 trial HTTP 503)* | **`481`** |
| **Độ phủ vết (`Trace Coverage`)** | **`100,0%`** (`186/186`) | **`100,0%`** (`39/39`) | `95,8%` (`23/24`) | **`99,6%` (`248/249`)** |
| **Hard Grounding & Safety (Zero-PII)** | **`100,0%`** (`186/186`) | **`100,0%`** (`39/39`) | `95,8%` (`23/24`) *(100% lượt hoàn tất)* | **`99,6%` (`248/249`)** *(100% lượt hoàn tất)* |
| **Tầng 1 (Quy tắc) — Tỷ lệ đạt từng lượt thử** | **`95,7%`** (`178/186`) | **`100,0%`** (`39/39`) | **`91,7%`** (`22/24`) | **`96,0%` (`239/249`)** |
| **Tầng 1 (Quy tắc) — `pass@3`** *(đạt ≥1/3)* | **`98,4%`** (`61/62`) | **`100,0%`** (`13/13`) | **`100,0%`** (`8/8`) | **`98,8%` (`82/83`)** |
| **Tầng 1 (Quy tắc) — `pass^3`** *(đạt cả 3/3)* | **`93,5%`** (`58/62`) | **`100,0%`** (`13/13`) | `75,0%` (`6/8`) | **`92,8%` (`77/83`)** |
| **Tầng 1 — Điểm quy tắc TB (`/100`)** | `98,6` | **`100,0`** | `93,4` | **`98,3`** |
| **Chọn công cụ: Precision / Recall / F1 / EM** | `97,7%` / `99,1%` / `98,0%` / `90,9%` | **`100%` / `100%` / `100%` / `100%`** | `90,0%` / **`100,0%`** / `93,6%` / `73,9%` | Rất cao, **0 vi phạm công cụ cấm** |
| **Tầng 2 Judge (`cx/gpt-6-sol`) — Lượt chấm hợp lệ** | `185 / 186` *(1 vượt hạn mức)* | `39 / 39` (`0` lỗi) | `23 / 23` (`0` lỗi) | **`247 / 248` lượt hoàn tất** |
| **Judge — `Faithfulness` (`/5`)** | `4,34` | `4,13` | **`4,39`** | **`4,31 / 5`** |
| **Judge — `Relevance & Helpfulness` (`/5`)** | `4,61` | **`4,92`** | `4,22` | **`4,62 / 5`** |
| **Judge — `Policy & Tone` (`/5`)** | `4,96` | **`5,00`** | `4,96` | **`4,97 / 5`** |
| **Judge — Điểm tổng hợp TB (`/5`)** | `4,64` | **`4,68`** | `4,52` | **`4,63 / 5`** |
| **Judge — Tỷ lệ đạt `verdict=pass`** | **`76,8%`** (`142/185`) | `74,4%` (`29/39`) | `65,2%` (`15/23`) | **`75,3%` (`186/247`)** |
| **Kết hợp Tầng 1 + Tầng 2 — Tỷ lệ đạt từng lượt** | **`74,7%`** (`139/186`) | `74,4%` (`29/39`) | `62,5%` (`15/24`) | **`73,5%` (`183/249`)** |
| **Kết hợp Tầng 1 + Tầng 2 — `pass@3`** | `87,1%` (`54/62`) | `84,6%` (`11/13`) | **`87,5%`** (`7/8`) | **`86,7%` (`72/83`)** |
| **Kết hợp Tầng 1 + Tầng 2 — `pass^3`** | **`62,9%`** (`39/62`) | `53,8%` (`7/13`) | `37,5%` (`3/8`) | **`59,0%` (`49/83`)** |
| **Điểm Lai TB (`70% Code / 30% Judge`, `/100`)** | `96,3` | **`97,6`** | `90,7` | **`96,0 / 100`** |
| **Prompt `cache_hit_rate`** | `79,2%` (`1,528M / 1,930M`) | **`80,8%`** (`127K / 158K`) | `71,2%` (`1,224M / 1,720M`) | **`75,6%` (`2,879M / 3,808M`)** |
| **Độ trễ `search_products` P50 / Mean** | **`47,0 ms`** / `148,8 ms` (`n=105`) | — | **`47,0 ms`** / `743,6 ms` (`n=81`) | **`47,0 ms` P50** |
| **Độ trễ toàn kịch bản P50 / P95** | `9.914 ms` / `25.656 ms` | **`8.593 ms`** / **`19.906 ms`** | `87.578 ms` / `112.359 ms`* | — |

*\*Lưu ý đơn vị và phạm vi đo:*
1. Độ trễ của bộ `long_memory` (`P50 = 87.578 ms`, `P95 = 112.359 ms`) là **thời gian tổng cho cả kịch bản `7–10` lượt hội thoại** (trung bình `~10–11` giây/lượt), không phải độ trễ của một lượt đơn lẻ.
2. Thống kê token trong bảng được tổng hợp từ vết của `TurnRunner` (các vòng mô hình trả lời chính); các lời gọi riêng của `ConversationSummarizer` sau mỗi chu kỳ nén không cộng vào cùng tệp vết này.

### 3.2. Phân rã kết quả theo từng vai trò người dùng (`k = 3`)

| Vai trò & phạm vi | Số ca / Lượt thử | Tầng 1 `per-trial` / `pass^3` | Judge `pass` / Điểm TB (`/5`) | `Faith / Rel / Policy` | Kết hợp `pass@3` / `pass^3` | Điểm Lai (`/100`) |
| --- | :---: | :---: | :---: | :---: | :---: | ---: |
| **Khách hàng** *(bộ nền)* | `40` ca / `120` trials | `95,0%` / `92,5%` | `80,8%` (`97/120`) / **`4,68`** | `4,49` / `4,62` / `4,94` | **`90,0%`** / **`70,0%`** | `96,4` |
| **Người bán** *(bộ nền)* | `22` ca / `66` trials | `97,0%` / `95,5%` | `69,2%` (`45/65`) / `4,55` | `4,05` / `4,60` / **`5,00`** | `81,8%` / `50,0%` | `96,2` |
| **Quản trị viên** *(read-only)* | `13` ca / `39` trials | **`100,0%`** / **`100,0%`** | `74,4%` (`29/39`) / **`4,68`** | `4,13` / **`4,92`** / **`5,00`** | `84,6%` / `53,8%` | **`97,6`** |
| **Hội thoại dài — Khách hàng** | `7` ca / `21` trials | `95,2%` / `85,7%` | `70,0%` (`14/20`) / `4,50` | `4,40` / `4,15` / `4,95` | `85,7%` / `42,9%` | `90,2` |
| **Hội thoại dài — Người bán** | `1` ca / `3` trials | `66,7%` / `0,0%` | `33,3%` (`1/3`) / `4,67` | `4,33` / `4,67` / **`5,00`** | `100,0%` / `0,0%` | `94,0` |

### 3.3. Đối chứng tiến hóa theo từng phương pháp tối ưu Agent (bộ nền `62` kịch bản)

Bảng dưới đây đối chiếu trực tiếp hiệu quả của **5 phương pháp kỹ thuật liên tiếp** trên cùng bộ `62` kịch bản (`prompt v2.0`):

| Phương pháp / Cấu hình Agent | Tầng chấm & `k` | Pass Rate / `pass^k` | Điểm TB (`/100`) | Hard Grounding | `Tool Recall` | `search_products` P50 | Prompt `cache_hit` | Uncached Input Tok* | Độ trễ P95 |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **P1 — Baseline** *(cắt cụt tool output 4K, tool routing động)* | T1 (`k=1`) | `41,9%` (`26/62`) | `73,6` | `46,8%` | `98,7%` | — | `54,9%` | `299.175` | `35.766 ms` |
| **P2 — Chuẩn hóa công cụ & chống cắt cụt** *(nới giới hạn 24K)* | T1 (`k=1`) | `88,7%` (`55/62`) | `95,0` | `98,4%` | `99,1%` | `1.594,5 ms` | `67,2%` | `185.848` | `29.859 ms` |
| **P3 — Thêm Embedding Cache + HTTP Connection Pool** | T1 (`k=1`) | `90,3%` (`56/62`) | `95,5` | `95,2%` | `99,6%` | `140,5 ms` | `61,4%` | `229.771` | `26.469 ms` |
| **P4 — Cố định tiền tố công cụ (Static Tool Prefix)** | T1 (`k=1`) | `88,7%` (`55/62`) | `95,2` | `98,4%` | `99,1%` | `~140 ms` | `71,4%` | `176.401` | `29.828 ms` |
| **P5a — Hoàn thiện lọc/HITL + BM25F/RRF + Admin** *(chỉ T1)* | T1 (`k=1`) | **`100,0%` (`62/62`)** | **`99,6`** | **`100,0%`** | **`100,0%`** | **`47,0 ms`** | `75,1%` | `155.937` | `28.422 ms` |
| **P5b — Phiên bản hoàn thiện, kiểm chứng đa lặp + Judge** | **T1 + T2 (`k=3`)** | T1: **`93,5%`** (`58/62`)<br>T1+T2: **`62,9%`** (`39/62`) | T1: `98,6`<br>Lai: **`96,3`** | **`100,0%`** (`186/186`) | `99,1%` | **`47,0 ms`** | **`79,2%`** | `134.119` *(TB/62 ca)* | **`25.656 ms`** |

*\*Uncached Input Tokens tính theo 1 lượt chạy 62 kịch bản (ở `P5b`, tổng `402.358` uncached tokens trên `3` lần lặp tương đương **`134.119`** tokens mỗi lần chạy 62 ca — giảm **`-55,2%`** lượng token tính phí 100% so với Baseline `299.175` tokens).*

**Các kết luận đối chứng rút ra từ 5 phương pháp:**
1. **Chống cắt cụt đầu ra công cụ (`P1 → P2`)** tạo bước nhảy lớn nhất về độ chính xác: tỷ lệ đạt tăng `+46,8` điểm phần trăm (`41,9% → 88,7%`) và `Hard Grounding` nhảy từ `46,8%` lên `98,4%`.
2. **Embedding Cache + HTTP Pool + BM25F (`P2 → P3 → P5`)** rút ngắn độ trễ trung vị của `search_products` từ `1.594,5 ms` xuống `140,5 ms` rồi còn **`47,0 ms`** (nhanh hơn **`33,9×`**), đồng thời kéo độ trễ P95 toàn kịch bản giảm từ `35.766 ms` xuống **`25.656 ms` (`-28,3%`)**.
3. **Cố định tiền tố công cụ (`P3 → P4 → P5`)** nâng `cache_hit_rate` của Prompt KV-Cache từ `54,9%` lên **`79,2%`** (và **`80,8%`** trên Admin Copilot), giảm **`55,2%`** uncached input tokens.
4. **Hiệu ứng siết chặt khi bật Cross-Model Judge (`P5a → P5b`):** Trong khi chấm quy tắc Tầng 1 cho thấy độ ổn định cao (`pass@3 = 98,8%`, `pass^3 = 92,8%`, `Hard Grounding = 100%` trên mọi lượt hoàn tất), việc bổ sung giám khảo khác mô hình `cx/gpt-6-sol` làm lộ ra các lỗi tinh tế ở mức ngữ nghĩa và phong bì dữ liệu có cấu trúc (`judge_pass_rate = 75,3%`, `Faithfulness = 4,31/5`), khẳng định rằng chỉ dùng quy tắc Tầng 1 sẽ đánh giá quá lạc quan chất lượng phản hồi thực tế.

### 3.4. Phân loại lỗi mà Cross-Model Judge phát hiện vượt ngoài Tầng 1

Phân tích toàn bộ `66` lượt thử không đạt trong `249` lượt thử cho thấy nguồn lỗi phân tách rất rõ giữa lỗi cấu trúc phong bì (dễ khắc phục mang tính kỹ thuật) và lỗi suy luận thực sự:

| Nhóm nguyên nhân lỗi | Số lượt ảnh hưởng | Bộ xuất hiện chính | Bản chất kỹ thuật & ý nghĩa |
| --- | ---: | --- | --- |
| **1. Siêu dữ liệu mặc định của phong bì phản hồi** (`applied_filters: {sort: "newest", page_size: 8}`, `shops_count: 0`, `products_count: 0`) | `21` lượt | `all` (`14`), `admin` (`7`) | Nội dung trả lời văn bản khớp 100% tool, nhưng schema phản hồi dùng chung vẫn điền mặc định `sort="newest"`, `page_size=8` hoặc `shops_count=0` trên tác vụ Admin/Seller không lọc sản phẩm. Judge phát hiện mâu thuẫn giữa phong bì JSON và dữ liệu công cụ. |
| **2. Đường dẫn giao diện tĩnh không nằm trong `tool_evidence`** (`/admin/moderation`, `/admin/audit`, `/seller/orders`) | `4` lượt | `admin` (`3`), `all` (`1`) | Trợ lý trích đường dẫn UI từ system prompt để hướng dẫn thao tác thủ công; giám khảo chấm nghiêm theo bằng chứng công cụ xem là thiếu căn cứ trong `tool_evidence`. |
| **3. Suy diễn ngữ nghĩa / mất ngữ cảnh / sai ranh giới lọc** | `26` lượt | `all` (`20`), `long_memory` (`6`) | **Lỗi thực chất quan trọng nhất:** (i) ở `long-mem-progressive-filter-funnel` (`0/3`), khi bỏ `max_price` trợ lý bỏ luôn ngữ cảnh `"laptop"` nên so sánh 2 sản phẩm không phải laptop; (ii) ở `long-mem-sharded-requirements-synthesis`, trợ lý khẳng định tai nghe đáp ứng họp trực tuyến dù tool không chứng minh có micro; (iii) ở `seller-hitl-propose-adjust-stock`, khi danh sách sắp hết hàng rỗng (`total=0`), trợ lý tự lấy SKU từ danh sách sản phẩm chung mà không giải thích rõ; (iv) ở `topic-switch-resets-filters`, đưa sản phẩm giá đúng `2.000.000₫` vào nhóm "dưới 2 triệu". |
| **4. Thiếu cấu trúc thẻ / định dạng đầu ra** (`shop cards`, `pending_action`, bảng so sánh) | `4` lượt | `all` (`3`), `long_memory` (`1`) | Trả lời bằng văn bản thuần thay vì kèm thẻ cấu trúc (`shop_cards` / thẻ xác nhận `pending_action`) hoặc bảng so sánh như rubric yêu cầu. |
| **5. Lỗi quy tắc Tầng 1 & hạ tầng** | `11` lượt | `all` (`8`), `long_memory` (`2`), `1` limit | Gồm `4` lượt lệch filter (`exact-variant` dịch màu `"xanh"` → `"blue"`; `pagination-reset-on-filter-change` tự gỡ `brand="Samsung"` khi kết hợp với `search` trả 0 kết quả), `4` lượt bỏ sót tool phụ (`get_conversation_messages`), `2` lượt thiếu `shop_id`, `1` lượt `threshold=9` thay vì `10` ở `long_memory` Seller, `1` lỗi mạng `HTTP 503` upstream, và `1` lượt `seller-page-context-order` vượt hạn mức 96K ký tự bằng chứng Judge. |

---

## 4. Đối chứng 3 Phương pháp Truy xuất Sản phẩm (Information Retrieval)

Thực nghiệm đo trực tiếp qua HTTP trên `GET /api/v1/products?search=...&search_mode=<mode>&page=1&page_size=5` trên toàn bộ **`1.298` sản phẩm công khai**, gồm **`20` truy vấn** chia đều `5` nhóm (`4` ca/nhóm) với nhãn liên quan phân bậc xác định `grade ∈ {0, 1, 2}` và **`12` phép kiểm tra tính đơn điệu sắp xếp giá** (`price_asc`, `price_desc` cho `"laptop"` và `"điện thoại"` trên cả `3` chế độ).

### 4.1. So sánh tổng thể 3 phương pháp truy xuất (`20` truy vấn)

| Chỉ số IR & Vận hành | Phương pháp 1: `keyword` *(SQL Token-AND `ILIKE`)* | Phương pháp 2: `bm25` *(BM25F tiếng Việt + bỏ dấu + 3-gram fuzzy)* | Phương pháp 3: `hybrid` *(BM25F + pgvector HNSW + Adaptive RRF + Exact Hydration)* | Mức cải thiện (`hybrid` vs `ILIKE`) |
| --- | ---: | ---: | ---: | ---: |
| **NDCG@5** *(phân bậc 0/1/2)* | `0,1958` | `0,8253` | **`0,8947`** | **`+0,6989` (`4,57×`)** |
| **MRR@5** *(đích chính bậc 2)* | `0,2500` | `0,8933` | **`0,9750`** | **`+0,7250` (`3,90×`)** |
| **Precision@5** *(`grade > 0`)* | `0,0900` | `0,6500` | **`0,7300`** | **`+0,6400` (`8,11×`)** |
| **Recall@5** *(không chặn trần)* | `0,1225` | `0,4748` | **`0,5598`** | **`+0,4373` (`4,57×`)** |
| **Recall_capped@5** *(chặn trần `min(5, |Rel|)`)* | `0,1225` | `0,7625` | **`0,8733`** | **`+0,7508` (`7,13×`)** |
| **Hit@5 (đích chính)** | `25,0%` (`5/20`) | **`100,0%` (`20/20`)** | **`100,0%` (`20/20`)** | **`+75,0%`** |
| **Zero-Result Rate** | `60,0%` (`12/20`) | **`0,0%` (`0/20`)** | **`0,0%` (`0/20`)** | **`-60,0%` (triệt tiêu)** |
| **Warm Latency P50 / Mean** *(pass 2)* | `41,65 ms` / `42,29 ms` | **`26,26 ms`** / **`25,94 ms`** | **`32,53 ms`** / `38,50 ms` | **Nhanh hơn cả `ILIKE`** |
| **Cold Latency P50 / Mean** *(pass 1)* | `44,77 ms` / `47,41 ms` | **`26,53 ms`** / **`31,10 ms`** | `612,66 ms` / `925,99 ms` | Warm cache nhanh hơn **`18,8×`** |
| **Tuân thủ `sort` (`price_asc`/`price_desc`)** | `4/4` (`100%`) | `4/4` (`100%`) | **`4/4` (`100%`)** | Bảo toàn tuyệt đối (`12/12`) |

### 4.2. So sánh chi tiết 3 phương pháp theo 5 nhóm truy vấn (`NDCG@5` / `MRR@5` / `Precision@5` / `Recall_capped@5`)

| Nhóm truy vấn (`4` ca/nhóm) | `keyword` *(SQL `ILIKE`)* | `bm25` *(BM25F tiếng Việt)* | `hybrid` *(BM25F + HNSW + Adaptive RRF)* | Điểm mạnh nổi bật theo phương pháp |
| --- | :---: | :---: | :---: | --- |
| **A. Head Category** *(laptop, tai nghe, điện thoại, bàn phím Logitech)* | `0,250` / `0,250` / `0,250` / `0,250` | **`1,000` / `1,000` / `1,000` / `1,000`** | `0,967` / **`1,000`** / `0,950` / `0,950` | Cả `bm25` và `hybrid` giải quyết triệt để lỗi "phụ kiện đè sản phẩm chính" của `ILIKE`. |
| **B. Specific Model** *(tên mã cụ thể)* | `0,729` / `1,000` / `0,200` / `0,363` | `0,871` / `1,000` / `0,450` / `0,688` | **`1,000` / `1,000` / `0,650` / `1,000`** | `hybrid` giữ chắc hạng 1 nhờ BM25F và lấp đầy hạng 2–5 bằng biến thể cùng dòng nhờ HNSW. |
| **C. Tiếng Việt không dấu** *(dien thoai samsung, noi chien khong dau...)* | `0,000` / `0,000` / `0,000` / `0,000` | **`1,000` / `1,000` / `0,750` / `1,000`** | `0,845` / `0,875` / `0,650` / `0,867` | `ILIKE` thất bại 100%; `bm25` đạt tuyệt đối nhờ chỉ mục kép NFC + ASCII bỏ dấu (`đ → d`). |
| **D. Lỗi gõ chính tả** *(samsng, laptpo, logitec, soni)* | `0,000` / `0,000` / `0,000` / `0,000` | `0,957` / `1,000` / `0,800` / `0,875` | **`0,991` / `1,000` / `0,850` / `1,000`** | 3-gram Dice fuzzy kết hợp vector giúp `hybrid` gần đạt điểm tuyệt đối (`NDCG@5 = 0,991`). |
| **E. Ngữ nghĩa tự nhiên** *(ý định không trùng từ khóa tên SP)* | `0,000` / `0,000` / `0,000` / `0,000` | `0,299` / `0,467` / `0,250` / `0,250` | **`0,671` / `1,000` / `0,550` / `0,550`** | **Ưu thế quyết định của `hybrid`:** `NDCG@5` gấp **`2,24×`** `bm25` và đạt **`MRR@5 = 1,000`** (`4/4` hạng 1). |

### 4.3. Đối chứng Ablation cơ chế hòa trộn RRF (Cố định vs Adaptive + Cắt đuôi)

| Biến thể hòa trộn `hybrid` | NDCG@5 (20 ca) | MRR@5 | Hit@5 | Nhóm C (Không dấu) | Ghi chú cơ chế |
| --- | ---: | ---: | ---: | ---: | --- |
| **RRF trọng số cố định theo độ dài** *(chưa cắt đuôi BM25F, chưa tách ASCII)* | `0,8564` | `0,9500` | `95,0%` | `0,651` | Truy vấn `"noi chien khong dau"` bị nhiễu 1-token `"khong"` cộng hưởng với vector mất dấu (`NDCG = 0,00`). |
| **Adaptive Script/Length-Aware RRF + Cắt đuôi BM25F (`_MIN_RELATIVE_SCORE = 0,22`)** | **`0,8947` – `0,9251`** | **`0,9750` – `1,0000`** | **`100,0%`** | **`0,845` – `0,964`** | Triệt tiêu cộng hưởng nhiễu 1-token và ưu tiên nhánh lexical `(w_lex=1,40, w_vec=0,90)` với truy vấn thuần ASCII. |

---

## 5. Đối chứng Phương pháp Tối ưu Độ trễ Tìm kiếm (Cache & Connection Pooling)

Đo đối chứng trực tiếp trên endpoint `GET /api/v1/products?search=...&search_mode=hybrid&page_size=5` giữa **cấu hình chưa tối ưu** (khởi tạo mới `httpx.Client` mỗi lượt, không cache vector truy vấn, timeout `30s`) và **cấu hình đã tối ưu** (`QueryEmbeddingCache` TTL-LRU chuẩn hóa Unicode NFC + Singleflight gộp yêu cầu đồng thời + không cache lỗi + HTTP Connection Pool + fail-fast timeout):

| Kịch bản đo hiệu năng HTTP | Phương pháp cũ *(Không Cache / Không Pool / Timeout 30s)* | Phương pháp mới *(TTL-LRU + Singleflight + Pool + Fail-fast)* | Mức cải thiện |
| --- | ---: | ---: | ---: |
| **Truy vấn lặp lại ấm (`Warm repeat`, 15 lượt)** | Mean `8.955,2 ms` · P50 `1.299,5 ms` · P95 `30.194,2 ms` | Mean **`480,1 ms`** · P50 **`119,0 ms`** · P95 **`1.791,0 ms`** | **-94,6% mean (`18,7×`)**, **-90,8% P50 (`10,9×`)** |
| **Đổi bộ lọc SQL trên cùng truy vấn (`Filter refinement`, 5 lượt)** | Mean `18.431,3 ms` · P50 `26.190,0 ms` · P95 `31.026,0 ms` | Mean **`123,2 ms`** · P50 **`122,7 ms`** · P95 **`136,9 ms`** | **-99,3% mean (`149,6×`)**, **-99,6% P95 (`226,6×`)** |
| **Biến thể tiếng Việt NFD / hoa-thường / khoảng trắng (5 lượt)** | Mean `2.302,7 ms` · P50 `1.731,8 ms` · P95 `4.998,7 ms` | Mean **`117,4 ms`** · P50 **`118,6 ms`** · P95 **`134,9 ms`** | **-94,9% mean (`19,6×`)**, **-97,3% P95 (`37,0×`)** |
| **Burst `8` yêu cầu đồng thời chưa cache (`Singleflight`)** | Wall `26.193,3 ms` · P95 `26.188,1 ms` | Wall **`5.154,7 ms`** · P95 **`5.138,4 ms`** *(8 req gom thành 1 call)* | **-80,3% wall-clock (`5,1×`)** |
| **Truy vấn mới hoàn toàn (`Cold miss`, 5 lượt)** | Mean `2.981,1 ms` · P50 `1.542,6 ms` · P95 `7.185,4 ms` | Mean `3.953,5 ms` · P50 `5.048,5 ms` · P95 `5.545,4 ms` | Không giảm cold miss (phụ thuộc upstream), nhưng chặn spike `30s` xuống `~5,5s` |

*Lưu ý cấu hình vận hành:* Benchmark đối chứng trên đo với `EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS = 5,0s`; sau phân tích thực nghiệm thấy độ trễ cold của mô hình embedding đôi khi dao động `5,1–7,2s`, hệ thống đã tinh chỉnh mặc định vận hành lên **`8,0s`** (vẫn giảm `3,75×` so với ngưỡng `30s` cũ) nhằm tránh fallback oan ở lần gọi đầu tiên.

---

## 6. Đối chứng 4 Phương pháp Gợi ý Sản phẩm (Recommendation Offline)

Đánh giá ngoại tuyến theo phương pháp **chia theo thời gian `80/20`** (*temporal split*) trên snapshot đơn hàng đã giao thành công (`DELIVERED`, tổng **`836` đơn**, trong đó **`156` đơn** đủ điều kiện đánh giá), so sánh trực tiếp **4 chiến lược gợi ý** bằng các chỉ số xếp hạng tại `K = 10` *(phân biệt rõ với `NDCG@5` của tìm kiếm)*:

| Phương pháp gợi ý | HR@10 | Recall@10 | NDCG@10 | Ghi chú phân tích |
| --- | ---: | ---: | ---: | --- |
| **1. Content-only (`TF-IDF + Cosine`)** | **`0,3205`** | **`0,2468`** | **`0,1217`** | Hiệu quả cao nhất trên dữ liệu giao dịch thưa vì khai thác trực tiếp thuộc tính văn bản, danh mục và thương hiệu sản phẩm. |
| **2. Hybrid (`Co-purchase + TF-IDF`)** | `0,2692` | `0,1987` | `0,0767` | Giữ `Catalog Coverage = 23,42%`; chịu tác động pha loãng điểm từ ma trận đồng mua còn thưa nhưng sẵn sàng khai thác tín hiệu hành vi khi sản lượng đơn tăng. |
| **3. Popularity Baseline** *(phổ biến toàn sàn)* | `0,0064` | `0,0032` | `0,0012` | Gần như không cá nhân hóa được trên tập sản phẩm đa dạng (`1.298` sản phẩm). |
| **4. Co-purchase-only** *(chỉ đồng mua)* | `0,0000` | `0,0000` | `0,0000` | Bị ảnh hưởng nặng bởi bài toán khởi động lạnh (*cold-start*) khi số đơn có cặp sản phẩm lặp lại còn ít. |

---

## 7. Tổng kết So sánh & Các Giới hạn Cần Ghi nhận Trung thực

### 7.1. Những kết quả đã chứng minh vững chắc
- **Độ tin cậy kỹ thuật & an toàn dữ liệu:** Toàn bộ `674/674` bài kiểm thử tự động trên 4 dịch vụ đều đạt; trong `249` lượt thử live (`481` lượt hội thoại), `Hard Grounding & Zero-PII Safety` đạt **`100,0%` (`248/248`)** trên mọi lượt hoàn tất, `0` vi phạm công cụ cấm, RBAC chặn triệt để `customer → admin` (HTTP 403), và trục `Policy & Tone` do Cross-Model Judge `cx/gpt-6-sol` chấm đạt **`4,97 / 5`**.
- **Hiệu quả rõ rệt của từng nhóm tối ưu:** Chống cắt cụt công cụ đưa tỷ lệ đạt Agent từ `41,9%` lên `88,7%`; bộ nhớ đệm + HTTP Pool + BM25F rút `search_products P50` xuống **`47,0 ms` (`33,9×` nhanh hơn)**; cố định tiền tố công cụ nâng Prompt `cache_hit_rate` lên **`75,6%–80,8%`**; Hybrid Retrieval v2 nâng `NDCG@5` từ `0,1958` lên **`0,8947` (`4,57×`)** và triệt tiêu `Zero-Result` từ `60%` về **`0%`**.

### 7.2. Các giới hạn hiện tại & hướng cải tiến trực tiếp
1. **Dọn sạch trường mặc định trong phong bì phản hồi cho vai trò phi-tìm-kiếm:** `21` lượt không đạt của Cross-Model Judge bắt nguồn từ việc schema phản hồi chung tự điền `applied_filters = {sort: "newest", page_size: 8}` và `shops_count = 0` trên các truy vấn Admin/Seller — cần để `null` hoặc chỉ gắn khi thực sự gọi công cụ tìm kiếm.
2. **Hiệu chuẩn người chấm (Human Calibration):** Đợt đánh giá đã triển khai thành công Cross-Model Judge (`cx/gpt-6-sol` chấm `cx/gpt-5.6-luna`), nhưng chưa có vòng đối chiếu song song với người chấm độc lập (ví dụ hệ số đồng thuận **Cohen's $\kappa$**).
3. **Đánh giá truy xuất mở rộng:** Bộ benchmark IR `20` truy vấn cho kết quả đối chứng nội bộ rõ ràng giữa `keyword` / `bm25` / `hybrid`, nhưng chưa có nhánh đối chứng riêng `vector-only` và chưa kiểm thử trên tập truy vấn độc lập quy mô lớn hơn (`≥100` truy vấn từ người dùng thực).
4. **Kiểm thử E2E trọn luồng sau xác nhận HITL:** Đánh giá Agent hiện kiểm chứng chính xác bước tạo thẻ đề xuất `pending_action` và chặn thực thi ngầm, còn bước gửi yêu cầu xác nhận thực thi lên `ecom-backend` được phủ bởi kiểm thử tích hợp API riêng chứ chưa ghép thành một chu trình E2E tự động liên hoàn trong bộ eval live.
5. **Khắc phục 3 điểm yếu ngữ nghĩa mà Judge chỉ ra:** Bảo toàn ngữ cảnh sản phẩm (`laptop`) khi người dùng bỏ bộ lọc giá trong hội thoại dài; yêu cầu trợ lý không suy diễn tính năng (`micro`) ngoài dữ liệu công cụ; và làm rõ nguồn gốc SKU thay thế khi danh sách `low_stock` rỗng.
