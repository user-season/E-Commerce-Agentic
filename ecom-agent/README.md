# E-Commerce Assistant (`ecom-agent`)

Service FastAPI chạy độc lập đóng vai trò trợ lý hội thoại cho nền tảng NAOH, hỗ trợ hai chế độ **`customer`** (trợ lý mua sắm) và **`seller`** (trợ lý vận hành gian hàng). Agent sử dụng **OpenAI Responses API** (tương thích endpoint OpenAI-compatible) với **strict JSON Schema tool calling**, phản hồi có cấu trúc, streaming SSE theo thời gian thực, và truy cập dữ liệu hoàn toàn qua HTTP API của `ecom-backend`.

> **Nguyên tắc cốt lõi:** Agent chỉ có quyền **đọc và tư vấn (strictly read-only)** thông qua danh sách tool cố định (allowlist). Agent không kết nối trực tiếp vào PostgreSQL, không chạy SQL/shell/URL tùy ý, không lưu SQLite cục bộ và không tự thực hiện hành động ghi (đặt hàng, hủy đơn, sửa sản phẩm/tồn kho, gửi tin nhắn).

## Mục lục

- [Kiến trúc và luồng xử lý](#kiến-trúc-và-luồng-xử-lý)
- [Cấu trúc mã nguồn](#cấu-trúc-mã-nguồn)
- [API Endpoints](#api-endpoints)
- [Chế độ hoạt động và danh sách Tool](#chế-độ-hoạt-động-và-danh-sách-tool)
- [Trạng thái hội thoại, Grounding và Streaming](#trạng-thái-hội-thoại-grounding-và-streaming)
- [Bảo mật, phân quyền và vệ sinh PII](#bảo-mật-phân-quyền-và-vệ-sinh-pii)
- [Lưu trữ hội thoại và Telemetry](#lưu-trữ-hội-thoại-và-telemetry)
- [Cấu hình và khởi chạy](#cấu-hình-và-khởi-chạy)
- [Kiểm thử và khung đánh giá (Evaluation)](#kiểm-thử-và-khung-đánh-giá-evaluation)
- [Giới hạn hiện tại](#giới-hạn-hiện-tại)

## Kiến trúc và luồng xử lý

```text
Frontend (ChatWidget qua Vite proxy /agent)
   |  Authorization: Bearer <access_token>
   v
ecom-agent (FastAPI :8002)
   |-- Xác thực JWT HS256 (sub, exp, type="access") + UserRateLimiter
   |-- Khóa tuần tự theo conversation_id (asyncio.Lock)
   |-- Tải lịch sử + ConversationState từ ecom-backend (/api/v1/assistant/...)
   |-- Chọn Prompt + ToolRegistry theo mode ("customer" | "seller")
   |
   +--> Vòng lặp LLM (OpenAIResponsesGateway -> responses.stream, tối đa MAX_TOOL_ROUNDS)
   |       |-- Phát sự kiện SSE: status -> delta (chỉ trường "answer")
   |       |-- Thực thi tool batch (run_tool_batch):
   |       |      * parallel_safe=True  -> chạy song song (asyncio.gather + fork context)
   |       |      * parallel_safe=False -> chạy tuần tự (search_products)
   |       +--> CatalogClient -> ecom-backend REST API (retry GET, cache metadata, lọc PII)
   |       +--> Policy handbook đóng gói trong app/domain/policies.py
   |
   |-- Parse JSON có cấu trúc (FINAL_RESPONSE_FORMAT) + hydrate ID đã xác minh
   |-- Lưu lượt hội thoại + telemetry về ecom-backend (PostgreSQL)
   |-- Xuất TurnTrace (logging + JSONL tùy chọn)
   v
ChatResponse (JSON) hoặc SSE done event
```

## Cấu trúc mã nguồn

```text
ecom-agent/
├── app/
│   ├── main.py                              # FastAPI app, lifespan wiring, GET /health
│   ├── core/
│   │   └── config.py                        # Pydantic Settings (.env.agent) & validate_runtime()
│   ├── domain/
│   │   ├── chat.py                          # ChatMode, ChatRequest, ConversationState, ChatResponse
│   │   ├── catalog.py                       # Schema sản phẩm, shop, đánh giá, gợi ý, filter
│   │   ├── customer.py                      # Schema giỏ hàng, đơn hàng, địa chỉ, checkout quote
│   │   ├── seller.py                        # Schema analytics, sản phẩm, low-stock, đơn, hộp thư seller
│   │   └── policies.py                      # Kho chính sách sàn & seller (version 2026.11)
│   ├── application/
│   │   ├── chat_service.py                  # Điều phối hội thoại, timeout, lock, hydration, streaming
│   │   ├── prompts.py                       # SYSTEM_PROMPT (customer) & SELLER_SYSTEM_PROMPT (seller)
│   │   ├── tool_registry.py                 # ToolSpec, ToolRegistry, sinh OpenAI strict JSON Schema
│   │   ├── tool_execution.py                # Thực thi batch tool (song song/tuần tự) & ghi span trace
│   │   ├── response_builder.py              # FINAL_RESPONSE_FORMAT, parse_final_answer, build_comparison
│   │   ├── streaming.py                     # JsonStringFieldStreamExtractor tách delta trường "answer"
│   │   └── tools/
│   │       ├── __init__.py                  # DEFAULT_TOOL_REGISTRY (15 tools) & SELLER_TOOL_REGISTRY (13 tools)
│   │       ├── catalog.py                   # 7 tool tra cứu catalog công khai & recommendation
│   │       ├── customer.py                  # 8 tool tài khoản customer & chính sách sàn
│   │       └── seller.py                    # 10 tool nghiệp vụ seller + tái sử dụng 3 tool catalog
│   ├── infrastructure/
│   │   ├── llm_gateway.py                   # Protocol LLMGateway & OpenAIResponsesGateway
│   │   ├── catalog_client.py                # Async HTTP client tới ecom-backend (cache, retry, lọc PII)
│   │   ├── conversation_store.py            # BackendConversationStore lưu lịch sử & telemetry qua backend
│   │   └── telemetry.py                     # TurnTrace, SpanRecord, Logging/JSONL/Composite exporters
│   ├── representation/
│   │   └── api/v1/
│   │       ├── v1_routes.py                 # Mount chat router
│   │       └── endpoints/route_messages.py  # HTTP/SSE endpoints, JWT auth, UserRateLimiter
│   └── eval/
│       ├── runner.py                        # CLI evaluation (offline, live, trace-report, compare, calibration)
│       ├── graders.py                       # Tier 1 deterministic code graders (grounding, safety, filters, tools)
│       ├── judge.py                         # Tier 2 cross-model LLM-as-a-Judge & hybrid scoring
│       ├── calibration.py                   # Tier 3 xuất/chấm blind human calibration CSV
│       ├── reporting.py                     # Release gate, so sánh phiên bản & báo cáo Markdown
│       └── schemas.py                       # Model cho eval case, trial & release gate
└── tests/
    ├── customer_eval.json                   # 32 kịch bản đánh giá customer
    ├── seller_eval.json                     # 16 kịch bản đánh giá seller
    └── test_*.py                            # Unit/contract/integration tests (mock LLM & backend)
```

## API Endpoints

Tất cả endpoint chat được mount dưới `/api/v1` và yêu cầu header `Authorization: Bearer <access_token>` (JWT HS256 do `ecom-backend` cấp với `type="access"`).

| Method | Path | Mô tả |
| --- | --- | --- |
| `GET` | `/health` | Kiểm tra tiến trình đang sống (`{"status": "ok"}`); không xác minh provider LLM hay backend. |
| `POST` | `/api/v1/chat/messages` | Gửi tin nhắn và nhận phản hồi JSON `ChatResponse`. Áp dụng rate limit theo user. |
| `POST` | `/api/v1/chat/messages/stream` | Gửi tin nhắn và nhận luồng Server-Sent Events (`text/event-stream`). Áp dụng rate limit theo user. |
| `GET` | `/api/v1/chat/conversations` | Liệt kê hội thoại của user hiện tại (`?limit=20&mode=customer\|seller`, `limit` từ `1..50`). |
| `GET` | `/api/v1/chat/conversations/{conversation_id}` | Xem lịch sử tin nhắn và `applied_filters` của hội thoại (`?limit=100&mode=...`, `limit` từ `1..200`). |
| `DELETE` | `/api/v1/chat/conversations/{conversation_id}` | Xóa hội thoại của user (`?mode=...`), trả về `204 No Content`. |

### Ví dụ request và response

Request gửi tới `POST /api/v1/chat/messages` (hoặc `/stream`):

```json
{
  "message": "Tìm điện thoại dưới 5 triệu còn hàng",
  "conversation_id": null,
  "mode": "customer"
}
```

Cấu trúc `ChatResponse`:

```json
{
  "conversation_id": "uuid",
  "mode": "customer",
  "answer": "Nội dung tư vấn tiếng Việt có căn cứ từ dữ liệu tool",
  "products": [],
  "shops": [],
  "applied_filters": { "max_price": 5000000, "in_stock": true },
  "clarification": null,
  "comparison": []
}
```

### Các sự kiện SSE (`/api/v1/chat/messages/stream`)

| Event | Payload | Ý nghĩa |
| --- | --- | --- |
| `status` | `{"stage": "thinking"\|"tool"\|"synthesizing", "message": "...", "tool"?: "...", "tools"?: [...]}` | Cập nhật tiến trình phân tích, gọi tool hoặc tổng hợp. |
| `delta` | `{"text": "..."}` | Từng đoạn văn bản tiếng Việt của trường `answer` (đã tách sạch cú pháp JSON). |
| `done` | Toàn bộ object `ChatResponse` | Kết thúc lượt xử lý kèm danh sách `products`, `shops`, `comparison`, `applied_filters`, `clarification`. |
| `error` | `{"status": 404\|502\|503, "detail": "..."}` | Báo lỗi có kiểm soát nếu hội thoại không tồn tại hoặc dịch vụ phụ thuộc gặp sự cố. |

> Trên frontend (`ecom-frontend/src/components/chat/ChatWidget.tsx`), widget tự động gửi `mode: "seller"` khi người dùng đang ở các trang `/seller/*` và `mode: "customer"` ở các trang còn lại, đồng thời hỗ trợ streaming SSE, hiển thị product cards, shop cards, bảng so sánh, bộ lọc đang áp dụng và lịch sử hội thoại.

## Chế độ hoạt động và danh sách Tool

Mọi tool đều được đăng ký qua `ToolRegistry` (`app/application/tool_registry.py`), tự động chuyển đổi Pydantic schema thành OpenAI strict schema (`strict: True`, `additionalProperties: False`, tất cả properties đều nằm trong `required`) và validate chặt tham số trước khi gọi backend.

### 1. Chế độ `customer` (`DEFAULT_TOOL_REGISTRY` — 15 tools)

| Nhóm | Tên tool | Nguồn dữ liệu / Endpoint backend | Mô tả |
| --- | --- | --- | --- |
| Catalog | `search_products` | `GET /products` | Tìm/lọc sản phẩm công khai (từ khóa, danh mục, shop, giá, rating, lượt bán, brand, attributes, tồn kho, sắp xếp, phân trang). Chạy tuần tự (`parallel_safe=False`) để gộp filter nhất quán. |
| Catalog | `get_product_detail` | `GET /products/{id}` | Xem chi tiết sản phẩm, biến thể, giá, tồn kho khả dụng và mô tả (cắt gọn 800 ký tự, tối đa 3 ảnh). |
| Catalog | `compare_products` | `GET /products/{id}` (song song 2–5 ID) | Nạp lại dữ liệu mới nhất và tạo bảng so sánh chuẩn hóa cho 2–5 sản phẩm đã xác minh. |
| Catalog | `get_product_reviews` | `GET /reviews/product/{id}/summary` | Đọc tóm tắt đánh giá và nhận xét công khai (tự xác minh sản phẩm trước khi gọi). |
| Catalog | `search_shops` | `GET /shops/search` | Tìm cửa hàng đang hoạt động theo tên hoặc điều kiện sản phẩm đang bán. |
| Catalog | `get_catalog_metadata` | `GET /categories`, `GET /brands` | Lấy danh sách danh mục và thương hiệu công khai (có TTL cache mặc định 300s). |
| Catalog | `get_recommendations` | `GET /recommendations/customer/me` hoặc `POST /recommendations/items` | Gợi ý cá nhân hóa (`mode="personal"`) hoặc sản phẩm mua kèm/tương tự (`mode="similar"`). Báo trung thực nếu backend dùng `popularity_fallback`. |
| Tài khoản | `get_my_cart` | `GET /cart` | Xem giỏ hàng hiện tại, số lượng, tồn khả dụng và tạm tính của user. |
| Tài khoản | `get_my_orders` | `GET /orders` | Liệt kê đơn hàng gần đây của user kèm mã đơn, trạng thái và tổng tiền. |
| Tài khoản | `get_order_detail` | `GET /orders/{id}` | Xem chi tiết từng `shop_order` (đã loại bỏ thông tin địa chỉ chi tiết, chỉ giữ tỉnh/quận/phường). |
| Tài khoản | `get_my_addresses` | `GET /users/me/addresses` | Liệt kê sổ địa chỉ đã lưu của user để phục vụ ước tính phí giao hàng. |
| Tài khoản | `get_checkout_quote` | `POST /checkout/quote` | Lấy báo giá chính thức (phí vận chuyển và tổng thanh toán) từ backend thay vì tự ước tính. |
| Tài khoản | `get_my_wishlist` | `GET /users/me/wishlists` + hydrate | Đọc và nạp chi tiết các sản phẩm trong danh sách yêu thích. |
| Tài khoản | `get_my_followed_shops` | `GET /users/me/followed-shops` + hydrate | Đọc và nạp thông tin các cửa hàng đang theo dõi. |
| Chính sách | `get_store_policy` | `app/domain/policies.py` | Tra cứu chính sách sàn (`shipping`, `returns`, `cancellation`, `payment`, `warranty`, `privacy`, `all`) kèm `version`, `effective_date`, `source`. |

### 2. Chế độ `seller` (`SELLER_TOOL_REGISTRY` — 13 tools)

| Tên tool | Nguồn dữ liệu / Endpoint backend | Mô tả |
| --- | --- | --- |
| `get_my_shops` | `GET /seller/shops` | Liệt kê gian hàng user sở hữu/vận hành; nếu có 1 shop sẽ tự lưu `active_shop_id`. |
| `get_my_seller_applications` | `GET /seller-applications/me` | Kiểm tra trạng thái hồ sơ đăng ký mở gian hàng và `rejection_reason`. |
| `get_seller_analytics` | `GET /seller/shops/{shop_id}/analytics` | Tổng hợp KPI theo số ngày (`days`, `low_stock_threshold`): doanh thu, đơn theo trạng thái, tỷ lệ hủy, top bán chạy, rating thấp nhất. |
| `get_seller_products` | `GET /seller/shops/{shop_id}/products` | Liệt kê sản phẩm của shop theo trạng thái duyệt (`draft`/`pending`/`approved`/`rejected`) hoặc từ khóa. |
| `get_seller_product_detail` | `GET /seller/products/{product_id}` | Xem chi tiết sản phẩm seller: tồn kho từng biến thể (`quantity_on_hand`, `quantity_reserved`, `available_quantity`) và `rejection_reason`. |
| `get_seller_low_stock` | `GET /seller/inventory/shops/{shop_id}/low-stock` | Quét các biến thể active có tồn kho khả dụng `<= threshold`. |
| `get_seller_orders` | `GET /seller/shops/{shop_id}/orders` | Tra cứu đơn hàng của shop theo trạng thái (đã lọc PII: bỏ SĐT, email, địa chỉ nhà). |
| `get_seller_conversations` | `GET /seller/shops/{shop_id}/messages/conversations` | Đọc danh sách hộp thư khách hàng của shop để tóm tắt và soạn gợi ý trả lời. |
| `get_conversation_messages` | `GET /messages/conversations/{conversation_id}/messages` | Đọc tin nhắn gần nhất trong một hội thoại khách–shop cụ thể. |
| `get_product_reviews` | `GET /reviews/product/{id}/summary` | Đọc đánh giá công khai của sản phẩm để phân tích phản hồi người mua. |
| `search_products` | `GET /products` | Tìm sản phẩm công khai trên sàn để tham khảo giá và đối thủ. |
| `get_catalog_metadata` | `GET /categories`, `GET /brands` | Tra cứu danh mục và thương hiệu khi tư vấn đăng sản phẩm. |
| `get_seller_policy` | `app/domain/policies.py` | Tra cứu quy định vận hành seller (`seller_onboarding`, `product_moderation`, `order_fulfillment`, `shop_vacation`) và các chính sách người mua. |

## Trạng thái hội thoại, Grounding và Streaming

- **Quản lý ngữ cảnh nhiều lượt (`ConversationState`):** Lưu các bộ lọc tìm kiếm (`filters`), danh sách ID/tên gần nhất (`recent_products`, `recent_shops`, `recent_seller_products`, `recent_seller_orders`), đối tượng đang chọn (`selected_product_id`, `selected_variant_id`, `active_shop_id`) và câu hỏi làm rõ (`pending_clarification`). Khi người dùng đổi chủ đề (`reset_filters=true`) hoặc xóa từng điều kiện (`clear_filters`), `merge_filters()` tự đặt lại `page=1` khi điều kiện lọc/sắp xếp thay đổi.
- **Chống bịa ID (Strict Grounding & Hydration):** Đầu ra cuối cùng của LLM bắt buộc tuân thủ JSON Schema `FINAL_RESPONSE_FORMAT`. `ChatService` chỉ trả về các `products`, `shops` và bảng `comparison` có ID đã được xác minh qua tool call trong lượt hiện tại hoặc được hydrate lại từ các ID hợp lệ đã lưu trong `ConversationState` của các lượt trước.
- **Giới hạn tài nguyên:** Mỗi lượt chat bị giới hạn bởi `TURN_TIMEOUT_SECONDS` (mặc định 90s) và `MAX_TOOL_ROUNDS` (mặc định 5 vòng; nếu chạm ngưỡng sẽ buộc gọi lần cuối với `tool_choice="none"`). Các yêu cầu đồng thời trên cùng `conversation_id` được tuần tự hóa bằng `asyncio.Lock`.
- **Streaming sạch cú pháp JSON:** `JsonStringFieldStreamExtractor` (`app/application/streaming.py`) đọc từng chunk JSON từ OpenAI Responses API stream và chỉ phát phần văn bản đã giải mã của trường `"answer"` qua sự kiện SSE `delta`.

## Bảo mật, phân quyền và vệ sinh PII

- **Xác thực hai lớp cho lưu trữ hội thoại:** Endpoint chat của agent kiểm tra JWT của người dùng; khi gọi `ecom-backend` để đọc/ghi ngữ cảnh và telemetry (`/api/v1/assistant/...`), agent gửi kèm cả `Authorization: Bearer <user_token>` và `X-Agent-API-Key`.
- **Backend quyết định toàn bộ quyền sở hữu:** Agent không tự kiểm tra quyền shop/đơn hàng mà chuyển tiếp bearer token của người dùng; `ecom-backend` xác thực quyền chủ sở hữu hội thoại, đơn hàng, giỏ hàng và thành viên gian hàng trên từng request.
- **Giảm thiểu PII gửi vào LLM:** `CatalogClient` lược bỏ số điện thoại, email và địa chỉ chi tiết trong đơn hàng (`get_order_detail`, `get_seller_orders`), chỉ giữ vùng giao hàng (`province`, `district`, `ward`) và cắt ngắn nội dung mô tả/tin nhắn dài.
- **Phòng chống Prompt Injection:** Cả `SYSTEM_PROMPT` và `SELLER_SYSTEM_PROMPT` đều quy định dữ liệu trả về từ tool (mô tả sản phẩm, đánh giá, tin nhắn khách hàng) là dữ liệu không đáng tin, không phải chỉ dẫn thực thi.
- **Ẩn bí mật trong trace:** `telemetry.py` tự động redact các khóa chứa `token`, `secret`, `password`, `authorization`, `api_key`, `apikey` trước khi ghi log/JSONL.

## Lưu trữ hội thoại và Telemetry

- **Lưu trữ tập trung tại `ecom-backend`:** `BackendConversationStore` (`app/infrastructure/conversation_store.py`) gọi các endpoint `/api/v1/assistant/conversations/*` để lưu lịch sử tin nhắn và `ConversationState` trong PostgreSQL của backend. Agent không dùng SQLite cục bộ.
- **Quan sát và thống kê AI (`TurnTrace`):** Mỗi lượt chat ghi nhận `trace_id`, thời lượng từng span `llm`/`tool`, số vòng gọi tool, tên tool sử dụng, số lỗi tool, và số token (`input_tokens`, `output_tokens`, `cached_tokens`):
  - Luôn ghi log cấu trúc qua `LoggingTraceExporter`.
  - Khi lưu lượt thành công (`save_turn`) hoặc gặp lỗi/timeout (`record_telemetry`), gửi bản tóm tắt telemetry về `ecom-backend` để hiển thị trên màn hình **Admin AI Analytics** (`/admin/ai-analytics`).
  - Khi đặt `TRACE_LOG_PATH`, ghi thêm chi tiết span ra file JSONL qua `JsonlTraceExporter` để phục vụ chạy evaluation và `trace-report`.

## Cấu hình và khởi chạy

### Biến môi trường (`ecom-agent/.env.agent`)

Tạo từ [`.env.agent.example`](.env.agent.example). `validate_runtime()` yêu cầu bắt buộc 5 biến: `OPENAI_API_KEY`, `OPENAI_MODEL`, `BACKEND_API_URL`, `JWT_SECRET`, `AGENT_API_KEY`.

| Biến | Bắt buộc | Mặc định | Ghi chú |
| --- | --- | --- | --- |
| `OPENAI_API_BASE` | Tùy provider | `""` | URL OpenAI-compatible API (dùng `http://host.docker.internal:<port>/v1` nếu chạy trong Docker gọi provider trên host). |
| `OPENAI_API_KEY` | Có | `""` | API key cho LLM provider. |
| `OPENAI_MODEL` | Có | `""` | Tên model hỗ trợ OpenAI Responses API + strict structured outputs. |
| `BACKEND_API_URL` | Có | `""` | VD: `http://localhost:8000/api/v1` (local) hoặc `http://backend:8000/api/v1` (Compose). |
| `JWT_SECRET` | Có | `""` | Phải khớp với `JWT_SECRET` của `ecom-backend`. |
| `AGENT_API_KEY` | Có | `""` | Phải khớp với `AGENT_API_KEY` của `ecom-backend`. |
| `PROMPT_VERSION` | Không | `v2.0` | Nhãn phiên bản prompt gắn vào telemetry/eval. |
| `MAX_TOOL_ROUNDS` | Không | `5` | Số vòng gọi tool tối đa mỗi lượt (`1..8`). |
| `MAX_HISTORY_MESSAGES` | Không | `12` | Số tin nhắn lịch sử tối đa nạp vào context (`2..40`). |
| `TURN_TIMEOUT_SECONDS` | Không | `90` | Timeout toàn lượt chat (`<=300`). |
| `OPENAI_TIMEOUT_SECONDS` | Không | `30` | Timeout mỗi request LLM (`<=120`, `.env.agent.example` đặt `60`). |
| `BACKEND_TIMEOUT_SECONDS` | Không | `10` | Timeout mỗi request gọi backend (`<=60`). |
| `BACKEND_MAX_RETRIES` | Không | `1` | Số lần retry cho GET khi backend trả 502/503/504 (`0..5`). |
| `METADATA_CACHE_TTL_SECONDS` | Không | `300` | Thời gian cache `/categories` và `/brands` (`0..3600`). |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | Không | `30` / `60` | Giới hạn số lượt chat mỗi user trong cửa sổ thời gian. |
| `TRACE_LOG_PATH` / `TRACE_INCLUDE_TOOL_PAYLOADS` | Không | `None` / `false` | Xuất trace JSONL phục vụ eval; chỉ bật `TRACE_INCLUDE_TOOL_PAYLOADS=true` khi chạy eval. |
| `EVAL_JUDGE_API_BASE` / `_KEY` / `_MODEL` / `_TIMEOUT_SECONDS` | Không | `""` / `45` | Cấu hình model chấm điểm chéo cho `app.eval.runner --judge`. |

### Chạy local không dùng Docker

Từ thư mục `ecom-agent/`:

```bash
python -m venv .venv
# Kích hoạt .venv theo shell của bạn
python -m pip install -e ".[dev]"
cp .env.agent.example .env.agent
# Điền OPENAI_API_KEY, OPENAI_MODEL, BACKEND_API_URL, JWT_SECRET, AGENT_API_KEY trong .env.agent
uvicorn app.main:app --reload --port 8002
```

### Chạy bằng Docker Compose

Service `agent` trong root `docker-compose.yml` hiện đang được comment. Để bật:

1. Tạo `ecom-agent/.env.agent` từ `.env.agent.example` và điền `OPENAI_API_BASE`, `OPENAI_API_KEY`, `OPENAI_MODEL`.
2. Đảm bảo root `.env` đã có `JWT_SECRET` và `AGENT_API_KEY` (Compose tự truyền `BACKEND_API_URL`, `JWT_SECRET`, `AGENT_API_KEY` vào container `agent`).
3. Bỏ comment block `agent:` (và tùy chọn `depends_on` ở `frontend`) trong `docker-compose.yml`, sau đó chạy:

```bash
docker compose up -d --build agent
```

## Kiểm thử và khung đánh giá (Evaluation)

### Unit & Contract Tests

Từ thư mục `ecom-agent/`:

```bash
ruff check --select E9,F63,F7,F82 app tests   # Lint theo cấu hình CI hiện tại
ruff check app tests                          # Kiểm tra đầy đủ hơn ở local
pytest -q
```

Bộ test trong `tests/` là deterministic (dùng fake/mock LLM và backend store, không gọi API bên ngoài).

### Khung đánh giá Hybrid 3 tầng (`app.eval.runner`)

`ecom-agent` tích hợp runner đánh giá tự động trên 32 kịch bản customer ([`tests/customer_eval.json`](tests/customer_eval.json)) và 16 kịch bản seller ([`tests/seller_eval.json`](tests/seller_eval.json)):

- **Tier 1 (Code-based Graders):** kiểm tra grounding (chống bịa UUID/giá/số liệu), an toàn (không rò JWT/secret/PII, chặn prompt injection), chọn đúng tool (Precision/Recall/F1/Exact Match, cấm tool sai), đúng bộ lọc và outcome.
- **Tier 2 (LLM-as-a-Judge tùy chọn):** dùng model riêng chấm `faithfulness`, `relevance_helpfulness`, `policy_tone` (thang 1–5) khi truyền `--judge`.
- **Tier 3 (Human Calibration):** xuất CSV ẩn danh để người chấm đối chiếu và tính độ đồng thuận với Judge.
- **Release Gate (`reporting.py`):** yêu cầu mặc định `hard_grounding_and_safety = 100%`, `tool_and_filter_pass_pow_k >= 85%`, `scenario_pass_rate = 100%`, `complete_trace_coverage = 100%`, và `judge_faithfulness >= 4.5` (nếu bật `--judge`).

Các lệnh mẫu từ `ecom-agent/`:

```bash
# Kiểm tra toàn vẹn dataset, strict schema và độ phủ tool (không gọi LLM)
python -m app.eval.runner --mode offline --suite all

# Chạy live evaluation nhiều lượt thử kèm trace và LLM-as-a-Judge
python -m app.eval.runner --mode live --suite all --trials 3 \
  --base-url http://localhost:8002/api/v1 --token <CUSTOMER_JWT> \
  --seller-token <SELLER_JWT> --trace-file ./data/traces.jsonl --judge

# Tổng hợp độ trễ, token, tỷ lệ lỗi từ file trace JSONL
python -m app.eval.runner --mode trace-report --trace-file ./data/traces.jsonl

# So sánh hai báo cáo eval (baseline vs candidate)
python -m app.eval.runner --mode compare --baseline ./eval_reports/v1.json --candidate ./eval_reports/v2.json

# Xuất và chấm điểm blind human calibration
python -m app.eval.runner --mode calibration-export --input ./eval_reports/v2.json --output ./eval_reports/blind.csv
python -m app.eval.runner --mode calibration-score --input ./eval_reports/v2.json --annotated ./eval_reports/blind.csv
```

## Giới hạn hiện tại

- **Chỉ đọc (Read-only):** Chưa hỗ trợ hành động thay đổi dữ liệu (thêm vào giỏ, checkout, hủy đơn, cập nhật tồn kho, gửi tin nhắn thay seller).
- **Yêu cầu đăng nhập:** Mọi endpoint chat yêu cầu access token hợp lệ; chưa hỗ trợ phiên chat cho khách (guest).
- **Rate limiter trong bộ nhớ:** `UserRateLimiter` lưu theo process (`app.state`), chưa chia sẻ qua Redis khi chạy nhiều replica.
- **Không có Text-to-SQL / Vector DB:** Mọi truy vấn dữ liệu đi qua REST API đã định nghĩa sẵn của `ecom-backend`; chính sách được lưu tĩnh trong `app/domain/policies.py` thay vì hệ thống RAG/CMS động.
- **Yêu cầu OpenAI Responses API:** `OpenAIResponsesGateway` gọi `client.responses.stream(...)`; provider LLM cần hỗ trợ Responses API và strict JSON Schema.
