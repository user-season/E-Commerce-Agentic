# E-Commerce Assistant (`ecom-agent`)

Service FastAPI chạy độc lập đóng vai trò trợ lý hội thoại cho nền tảng NAOH, hỗ trợ ba chế độ theo vai trò: **`customer`** (trợ lý mua sắm), **`seller`** (trợ lý vận hành gian hàng) và **`admin`** (trợ lý giám sát vận hành sàn). Agent sử dụng **OpenAI Responses API** (tương thích endpoint OpenAI-compatible, hỗ trợ retry/backoff và fallback model) với **strict JSON Schema tool calling**, middleware pipeline, dynamic intent routing, tóm tắt hội thoại cuộn (rolling summary), phản hồi có cấu trúc, streaming SSE theo thời gian thực và truy cập dữ liệu hoàn toàn qua HTTP API của `ecom-backend`.

> **Nguyên tắc an toàn (Read-only + HITL):** Trong vòng lặp LLM, agent chỉ được phép gọi các tool **đọc dữ liệu** và các tool **đề xuất hành động (`propose_*`)** thuộc allowlist cố định. Agent không kết nối trực tiếp vào PostgreSQL, không chạy SQL/shell/URL tùy ý, không lưu SQLite cục bộ và **không bao giờ tự ý thực thi thao tác ghi**. Mọi thay đổi dữ liệu (8 hành động cho `customer`/`seller`) đều đi theo cơ chế **Human-in-the-Loop (HITL)**: LLM trả về `pending_action` (`requires_confirmation: true`) để giao diện hiển thị thẻ xác nhận; thao tác chỉ được thực thi qua `POST /api/v1/chat/actions/execute` sau khi người dùng bấm Xác nhận. Chế độ `admin` hoàn toàn chỉ đọc (read-only).

## Mục lục

- [Kiến trúc và luồng xử lý](#kiến-trúc-và-luồng-xử-lý)
- [Cấu trúc mã nguồn](#cấu-trúc-mã-nguồn)
- [API Endpoints](#api-endpoints)
- [Chế độ hoạt động và danh sách Tool](#chế-độ-hoạt-động-và-danh-sách-tool)
- [Hành động Human-in-the-Loop (HITL)](#hành-động-human-in-the-loop-hitl)
- [Trạng thái hội thoại, Middleware, Grounding và Streaming](#trạng-thái-hội-thoại-middleware-grounding-và-streaming)
- [Bảo mật, phân quyền và vệ sinh PII](#bảo-mật-phân-quyền-và-vệ-sinh-pii)
- [Lưu trữ hội thoại, Feedback và Telemetry](#lưu-trữ-hội-thoại-feedback-và-telemetry)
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
   |-- Khóa tuần tự theo conversation_id (InMemoryConversationLockManager / asyncio.Lock)
   |-- Tải lịch sử + ConversationState từ ecom-backend (/api/v1/assistant/...)
   |-- Chọn AgentProfile theo mode ("customer" | "seller" | "admin")
   |-- Middleware pre-LLM:
   |      * GuardrailsMiddleware.check_scope_refusal() -> chặn nhanh ngoài phạm vi (scope_guard)
   |      * HistoryCompactorMiddleware -> bơm running_summary/pinned_facts, cắt lịch sử cũ
   |      * PageContextMiddleware -> bơm pathname/product_id/shop_id/order_id đang xem
   |      * GuardrailsMiddleware.before_turn() -> nhắc nhở phòng chống prompt injection
   |-- Dynamic Intent Router (mặc định ENABLE_INTENT_ROUTING=False để cố định Prompt Cache prefix; có thể bật tùy chọn)
   |
   +--> Vòng lặp LLM (TurnRunner -> OpenAIResponsesGateway -> responses.stream, tối đa MAX_TOOL_ROUNDS)
   |       |-- Retry backoff cho lỗi tạm thời & fallback sang OPENAI_FALLBACK_MODEL (trước khi stream)
   |       |-- Phát sự kiện SSE: status -> delta (chỉ trường "answer")
   |       |-- Thực thi tool batch (run_tool_batch):
   |       |      * parallel_safe=True  -> chạy song song (asyncio.gather + fork context)
   |       |      * parallel_safe=False -> chạy tuần tự (search_products, propose_*)
   |       +--> CatalogClient -> ecom-backend REST API (retry GET, cache metadata, lọc PII, fallback nới lỏng tìm kiếm)
   |       +--> Policy handbook đóng gói trong app/domain/policies.py
   |
   |-- Parse JSON có cấu trúc (FINAL_RESPONSE_FORMAT) + hydrate ID đã xác minh
   |-- GuardrailsMiddleware.after_response() -> kiểm tra ranh giới pending_action theo mode
   |-- ConversationSummarizer -> cập nhật running_summary & pinned_facts khi hội thoại dài
   |-- Lưu lượt hội thoại + telemetry về ecom-backend (PostgreSQL)
   |-- Xuất TurnTrace (logging + JSONL tùy chọn)
   v
ChatResponse (JSON) hoặc SSE done event

Luồng xác nhận hành động HITL (tách biệt vòng lặp LLM):
Frontend (ChatActionCard: bấm Xác nhận)
   |-- POST /api/v1/chat/actions/execute (kèm Bearer token của user)
   v
ActionExecutor -> BackendActionsClient -> ecom-backend REST API -> ActionExecuteResponse
```

## Cấu trúc mã nguồn

```text
ecom-agent/
├── app/
│   ├── main.py                                   # FastAPI app, lifespan wiring, GET /health
│   ├── core/
│   │   ├── config.py                             # Pydantic Settings (.env.agent) & validate_runtime()
│   │   └── errors.py                             # Chuẩn hóa lỗi dịch vụ (AssistantUnavailable, ConversationNotFound)
│   ├── domain/
│   │   ├── chat.py                               # ChatMode (customer|seller|admin), PageContext, ChatRequest, ConversationState, ChatResponse
│   │   ├── actions.py                            # PendingAction, ActionExecuteRequest/Response, TurnFeedbackRequest/Response
│   │   ├── catalog.py                            # Schema sản phẩm, shop, đánh giá, gợi ý, filter
│   │   ├── customer.py                           # Schema giỏ hàng, đơn hàng, địa chỉ, checkout quote
│   │   ├── seller.py                             # Schema analytics, sản phẩm, low-stock, đơn, hộp thư seller
│   │   └── policies.py                           # Kho chính sách sàn & seller (version 2026.11)
│   ├── application/
│   │   ├── chat_service.py                       # Facade điều phối persistence, lock, profile, summarizer & TurnRunner
│   │   ├── turn_runner.py                        # Thực thi vòng lặp LLM/tool, middleware hooks, streaming & trace
│   │   ├── agent_profiles.py                     # AgentProfile & AgentProfileRegistry (customer, seller, admin)
│   │   ├── ports.py                              # Protocols: TurnMiddleware, ConversationLockManager, Store adapter
│   │   ├── prompts.py                            # SYSTEM_PROMPT (customer) & SELLER_SYSTEM_PROMPT (seller) + builder
│   │   ├── prompts_modes.py                      # ADMIN_SYSTEM_PROMPT (admin)
│   │   ├── tool_registry.py                      # ToolSpec, ToolRegistry, ToolContext
│   │   ├── tool_schema.py                        # Sinh OpenAI strict JSON Schema từ Pydantic model
│   │   ├── tool_execution.py                     # Thực thi batch tool (song song/tuần tự) & ghi span trace
│   │   ├── hydration.py                          # Hydrate sản phẩm/shop đã xác minh & tạo dòng so sánh
│   │   ├── response_builder.py                   # FINAL_RESPONSE_FORMAT, parse_final_answer, build_comparison
│   │   ├── streaming.py                          # JsonStringFieldStreamExtractor tách delta trường "answer"
│   │   ├── summarizer.py                         # ConversationSummarizer (rolling summary + pinned_facts + fallback)
│   │   ├── actions/
│   │   │   ├── proposals.py                      # 4 tool propose_* (customer) & 4 tool propose_* (seller)
│   │   │   └── executor.py                       # ActionExecutor thực thi hành động HITL đã xác nhận
│   │   ├── middlewares/
│   │   │   ├── __init__.py                       # build_default_middlewares()
│   │   │   ├── history_compactor.py              # Bơm running_summary/pinned_facts & giới hạn lịch sử gần nhất
│   │   │   ├── page_context.py                   # Bơm ngữ cảnh màn hình đang xem (pathname, product/shop/order ID)
│   │   │   ├── guardrails.py                     # Chặn off-topic, phòng prompt-injection, kiểm tra ranh giới pending_action
│   │   │   ├── scope_guard.py                    # Luật chặn nhanh các yêu cầu ngoài phạm vi NAOH Shop trước khi gọi LLM
│   │   │   └── intent_router.py                  # Thu hẹp tập tool cho customer theo ý định (policy/order/shopping)
│   │   └── tools/
│   │       ├── __init__.py                       # DEFAULT/CUSTOMER_ACTION/SELLER/SELLER_ACTION/ADMIN_TOOL_REGISTRY
│   │       ├── catalog.py                        # 7 tool tra cứu catalog công khai & recommendation
│   │       ├── catalog_schemas.py                # Schema tham số search_products & search_shops
│   │       ├── search_enhancer.py                # Nới lỏng truy vấn tiếng Việt khi tìm kiếm trả 0 kết quả
│   │       ├── customer.py                       # 8 tool tài khoản customer & chính sách sàn
│   │       ├── seller.py                         # 10 tool nghiệp vụ seller + tái sử dụng 3 tool catalog
│   │       └── admin.py                          # 4 tool vận hành chỉ đọc cho chế độ admin
│   ├── infrastructure/
│   │   ├── llm_gateway.py                        # Protocol LLMGateway & OpenAIResponsesGateway (retry + fallback model)
│   │   ├── http_client.py                        # Helper HTTP async (retry GET, xử lý lỗi)
│   │   ├── catalog_client.py                     # Facade gọi ecom-backend (catalog, customer, seller, admin)
│   │   ├── backend/
│   │   │   ├── catalog.py                        # Client catalog/shop/reviews/recommendations + cache metadata
│   │   │   ├── customer.py                       # Client cart/orders/addresses/quote/wishlist/followed-shops
│   │   │   ├── seller.py                         # Client shops/analytics/products/low-stock/orders/inbox seller
│   │   │   ├── admin.py                          # Client dashboard/system-health/ai-overview/pending-products admin
│   │   │   ├── actions.py                        # BackendActionsClient thực thi 8 hành động HITL đã xác nhận
│   │   │   ├── sanitizer.py                      # Lược bỏ PII (SĐT, email, địa chỉ chi tiết) & rút gọn payload
│   │   │   └── errors.py                         # CatalogNotFound, CatalogRequestError, CatalogUnavailable
│   │   ├── conversation_store.py                 # BackendConversationStore lưu lịch sử & telemetry qua backend
│   │   ├── feedback_client.py                    # BackendFeedbackClient gửi đánh giá up/down theo trace_id
│   │   ├── rate_limiter.py                       # UserRateLimiter theo cửa sổ thời gian trong bộ nhớ
│   │   └── telemetry.py                          # TurnTrace, SpanRecord, Logging/JSONL/Composite exporters
│   ├── representation/
│   │   └── api/
│   │       ├── dependencies.py                   # JWT auth, rate limit, DI cho ChatService/ActionExecutor/FeedbackClient
│   │       └── v1/
│   │           ├── v1_routes.py                  # Mount route_messages & route_actions
│   │           └── endpoints/
│   │               ├── route_messages.py         # Chat JSON, SSE stream, CRUD hội thoại
│   │               └── route_actions.py          # Thực thi HITL action & gửi turn feedback
│   └── eval/
│       ├── runner.py                             # CLI evaluation (offline, live, trace-report, compare, calibration)
│       ├── graders.py                            # Tier 1 deterministic graders (grounding, safety, filters, tools)
│       ├── graders_v2.py                         # Tier 1 v2 graders (HITL boundary, off-topic, page_context, hybrid search)
│       ├── judge.py                              # Tier 2 cross-model LLM-as-a-Judge & hybrid scoring
│       ├── calibration.py                        # Tier 3 xuất/chấm blind human calibration CSV
│       ├── reporting.py                          # Release gate, so sánh phiên bản & báo cáo Markdown
│       └── schemas.py                            # Model cho eval case, trial & release gate
└── tests/
    ├── customer_eval.json                        # 40 kịch bản đánh giá customer
    ├── seller_eval.json                          # 22 kịch bản đánh giá seller
    └── test_*.py                                 # Unit/contract/integration tests (mock LLM & backend)
```

## API Endpoints

Tất cả endpoint chat, hành động và feedback được mount dưới `/api/v1` và yêu cầu header `Authorization: Bearer <access_token>` (JWT HS256 do `ecom-backend` cấp với `type="access"`).

| Method | Path | Mô tả |
| --- | --- | --- |
| `GET` | `/health` | Kiểm tra tiến trình đang sống (`{"status": "ok"}`); không xác minh provider LLM hay backend. |
| `POST` | `/api/v1/chat/messages` | Gửi tin nhắn và nhận phản hồi JSON `ChatResponse`. Áp dụng rate limit theo user. |
| `POST` | `/api/v1/chat/messages/stream` | Gửi tin nhắn và nhận luồng Server-Sent Events (`text/event-stream`). Áp dụng rate limit theo user. |
| `GET` | `/api/v1/chat/conversations` | Liệt kê hội thoại của user hiện tại (`?limit=20&mode=customer\|seller\|admin`, `limit` từ `1..50`). |
| `GET` | `/api/v1/chat/conversations/{conversation_id}` | Xem lịch sử tin nhắn và `applied_filters` của hội thoại (`?limit=100&mode=...`, `limit` từ `1..200`). |
| `DELETE` | `/api/v1/chat/conversations/{conversation_id}` | Xóa hội thoại của user (`?mode=...`), trả về `204 No Content`. |
| `POST` | `/api/v1/chat/actions/execute` | Thực thi hành động HITL đã được người dùng xác nhận (`ActionExecuteRequest` -> `ActionExecuteResponse`). Áp dụng rate limit theo user. |
| `POST` | `/api/v1/chat/feedback` | Gửi đánh giá phản hồi `up`/`down` và ghi chú tùy chọn theo `trace_id` (`TurnFeedbackRequest` -> `TurnFeedbackResponse`). |

### Ví dụ request và response

Request gửi tới `POST /api/v1/chat/messages` (hoặc `/stream`):

```json
{
  "message": "Tìm điện thoại dưới 5 triệu còn hàng",
  "conversation_id": null,
  "mode": "customer",
  "page_context": {
    "pathname": "/products",
    "product_id": null,
    "shop_id": null,
    "order_id": null
  }
}
```

Cấu trúc `ChatResponse`:

```json
{
  "conversation_id": "uuid",
  "mode": "customer",
  "trace_id": "hex-trace-id",
  "answer": "Nội dung tư vấn tiếng Việt có căn cứ từ dữ liệu tool",
  "products": [],
  "shops": [],
  "applied_filters": { "max_price": 5000000, "in_stock": true },
  "clarification": null,
  "comparison": [],
  "pending_action": null
}
```

### Các sự kiện SSE (`/api/v1/chat/messages/stream`)

| Event | Payload | Ý nghĩa |
| --- | --- | --- |
| `status` | `{"stage": "thinking"\|"tool"\|"synthesizing", "message": "...", "tool"?: "...", "tools"?: [...]}` | Cập nhật tiến trình phân tích, gọi tool hoặc tổng hợp. |
| `delta` | `{"text": "..."}` | Từng đoạn văn bản tiếng Việt của trường `answer` (đã tách sạch cú pháp JSON). |
| `done` | Toàn bộ object `ChatResponse` | Kết thúc lượt xử lý kèm `trace_id`, `products`, `shops`, `comparison`, `applied_filters`, `clarification`, `pending_action`. |
| `error` | `{"status": 404\|502\|503, "detail": "..."}` | Báo lỗi có kiểm soát nếu hội thoại không tồn tại hoặc dịch vụ phụ thuộc gặp sự cố. |

> Trên frontend (`ecom-frontend/src/components/chat/ChatWidget.tsx` và `chatHelpers.tsx`), widget xác định danh sách chế độ được phép theo vai trò của tài khoản đăng nhập (`customer` cho mọi user đã đăng nhập, thêm `seller` khi có role `SELLER`, thêm `admin` khi có role `ADMIN`), cho phép chuyển đổi chế độ trực tiếp trên header của widget, tự động trích xuất `page_context` (`pathname`, `product_id`, `shop_id`, `order_id`) từ URL hiện tại, hỗ trợ streaming SSE, hiển thị product/shop cards, bảng so sánh, bộ lọc đang áp dụng, thẻ xác nhận hành động HITL (`ChatActionCard`), nút đánh giá `up`/`down` và lịch sử hội thoại.

## Chế độ hoạt động và danh sách Tool

Mọi tool đều được đăng ký qua `ToolRegistry` (`app/application/tool_registry.py`), tự động chuyển đổi Pydantic schema thành OpenAI strict schema (`strict: True`, `additionalProperties: False`, tất cả properties đều nằm trong `required`) qua `app/application/tool_schema.py` và validate chặt tham số trước khi gọi backend.

Trong runtime mặc định (`app/main.py`), `build_default_profile_registry(include_action_proposals=True)` kích hoạt 3 profile: `customer` (19 tools = 15 đọc + 4 đề xuất HITL), `seller` (17 tools = 13 đọc + 4 đề xuất HITL) và `admin` (4 tools đọc).

### 1. Chế độ `customer` (`CUSTOMER_ACTION_TOOL_REGISTRY` — 19 tools: 15 read-only + 4 HITL proposals)

| Nhóm | Tên tool | Nguồn dữ liệu / Endpoint backend | Mô tả |
| --- | --- | --- | --- |
| Catalog | `search_products` | `GET /products` | Tìm/lọc sản phẩm công khai (từ khóa, danh mục, shop, giá, rating, lượt bán, brand, attributes, tồn kho, sắp xếp, phân trang). Chạy tuần tự (`parallel_safe=False`) để gộp filter nhất quán; tự nới lỏng truy vấn tiếng Việt qua `search_enhancer` khi trả 0 kết quả. |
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
| HITL Proposal | `propose_add_to_cart` | Không gọi ghi (gắn `pending_action`) | Đề xuất thêm biến thể sản phẩm đã xác minh vào giỏ hàng; chờ user bấm Xác nhận. |
| HITL Proposal | `propose_toggle_wishlist` | Không gọi ghi (gắn `pending_action`) | Đề xuất thêm/xóa sản phẩm đã xác minh trong danh sách yêu thích; chờ user xác nhận. |
| HITL Proposal | `propose_follow_shop` | Không gọi ghi (gắn `pending_action`) | Đề xuất theo dõi/bỏ theo dõi cửa hàng đã xác minh; chờ user xác nhận. |
| HITL Proposal | `propose_cancel_order` | Không gọi ghi (gắn `pending_action`) | Đề xuất hủy phần đơn `PENDING`/`CONFIRMED` hợp lệ; chờ user xác nhận. |

### 2. Chế độ `seller` (`SELLER_ACTION_TOOL_REGISTRY` — 17 tools: 13 read-only + 4 HITL proposals)

| Nhóm | Tên tool | Nguồn dữ liệu / Endpoint backend | Mô tả |
| --- | --- | --- | --- |
| Gian hàng | `get_my_shops` | `GET /seller/shops` | Liệt kê gian hàng user sở hữu/vận hành; nếu có 1 shop sẽ tự lưu `active_shop_id`. |
| Gian hàng | `get_my_seller_applications` | `GET /seller-applications/me` | Kiểm tra trạng thái hồ sơ đăng ký mở gian hàng và `rejection_reason`. |
| Gian hàng | `get_seller_analytics` | `GET /seller/shops/{shop_id}/analytics` | Tổng hợp KPI theo số ngày (`days`, `low_stock_threshold`): doanh thu, đơn theo trạng thái, tỷ lệ hủy, top bán chạy, rating thấp nhất. |
| Sản phẩm & kho | `get_seller_products` | `GET /seller/shops/{shop_id}/products` | Liệt kê sản phẩm của shop theo trạng thái duyệt (`draft`/`pending`/`approved`/`rejected`) hoặc từ khóa. |
| Sản phẩm & kho | `get_seller_product_detail` | `GET /seller/products/{product_id}` | Xem chi tiết sản phẩm seller: tồn kho từng biến thể (`quantity_on_hand`, `quantity_reserved`, `available_quantity`) và `rejection_reason`. |
| Sản phẩm & kho | `get_seller_low_stock` | `GET /seller/inventory/shops/{shop_id}/low-stock` | Quét các biến thể active có tồn kho khả dụng `<= threshold`. |
| Đơn hàng & CSKH | `get_seller_orders` | `GET /seller/shops/{shop_id}/orders` | Tra cứu đơn hàng của shop theo trạng thái (đã lọc PII: bỏ SĐT, email, địa chỉ nhà). |
| Đơn hàng & CSKH | `get_seller_conversations` | `GET /seller/shops/{shop_id}/messages/conversations` | Đọc danh sách hộp thư khách hàng của shop để tóm tắt và soạn gợi ý trả lời. |
| Đơn hàng & CSKH | `get_conversation_messages` | `GET /messages/conversations/{conversation_id}/messages` | Đọc tin nhắn gần nhất trong một hội thoại khách–shop cụ thể. |
| Tham khảo sàn | `get_product_reviews` | `GET /reviews/product/{id}/summary` | Đọc đánh giá công khai của sản phẩm để phân tích phản hồi người mua. |
| Tham khảo sàn | `search_products` | `GET /products` | Tìm sản phẩm công khai trên sàn để tham khảo giá và đối thủ. |
| Tham khảo sàn | `get_catalog_metadata` | `GET /categories`, `GET /brands` | Tra cứu danh mục và thương hiệu khi tư vấn đăng sản phẩm. |
| Chính sách | `get_seller_policy` | `app/domain/policies.py` | Tra cứu quy định vận hành seller (`seller_onboarding`, `product_moderation`, `order_fulfillment`, `shop_vacation`) và các chính sách người mua. |
| HITL Proposal | `propose_advance_order` | Không gọi ghi (gắn `pending_action`) | Đề xuất chuyển đơn hàng của shop sang bước xử lý tiếp theo; chờ seller xác nhận. |
| HITL Proposal | `propose_reply_review` | Không gọi ghi (gắn `pending_action`) | Đề xuất gửi phản hồi cho đánh giá sản phẩm; chờ seller xác nhận. |
| HITL Proposal | `propose_send_message` | Không gọi ghi (gắn `pending_action`) | Đề xuất gửi tin nhắn đã soạn vào hội thoại khách–shop; chờ seller xác nhận. |
| HITL Proposal | `propose_adjust_stock` | Không gọi ghi (gắn `pending_action`) | Đề xuất điều chỉnh tồn kho (`delta`, `reason`) cho SKU của shop; chờ seller xác nhận. |

### 3. Chế độ `admin` (`ADMIN_TOOL_REGISTRY` — 4 read-only operational tools)

| Tên tool | Endpoint backend | Mô tả |
| --- | --- | --- |
| `get_admin_dashboard` | `GET /admin/dashboard` | Tải KPI toàn sàn: người dùng, gian hàng, đơn hàng, sản phẩm, hàng đợi kiểm duyệt và lượt AI 7 ngày. |
| `get_admin_system_health` | `GET /admin/system/health` | Kiểm tra trạng thái sống và độ trễ của Backend, PostgreSQL, AI Agent, Recommendation API, MinIO, Recommendation DB và Worker. |
| `get_admin_ai_analytics` | `GET /admin/ai/overview` | Tổng hợp chỉ số vận hành AI Assistant theo số ngày (`1\|7\|30\|90`) và chế độ (`all\|customer\|seller\|admin`): số lượt, độ trễ, tỷ lệ lỗi, token và mức độ hài lòng. |
| `get_admin_pending_products` | `GET /admin/products/pending` | Liệt kê danh sách sản phẩm đang chờ quản trị viên kiểm duyệt (tối đa 20 mục đầu kèm tổng số). |

## Hành động Human-in-the-Loop (HITL)

Khi người dùng bấm **Xác nhận** trên `ChatActionCard`, frontend gửi `POST /api/v1/chat/actions/execute`. `ActionExecutor` (`app/application/actions/executor.py`) kiểm tra tham số và gọi `BackendActionsClient` (`app/infrastructure/backend/actions.py`) bằng chính JWT của người dùng:

| `action_type` | Chế độ | Endpoint backend được gọi |
| --- | --- | --- |
| `add_to_cart` | `customer` | `POST /cart/items` |
| `toggle_wishlist` | `customer` | `POST` / `DELETE /users/me/wishlists/{product_id}` |
| `follow_shop` | `customer` | `POST` / `DELETE /users/me/followed-shops/{shop_id}` |
| `cancel_shop_order` | `customer` | `POST /orders/shop-orders/{shop_order_id}/cancel` |
| `advance_shop_order` | `seller` | `POST /seller/orders/{shop_order_id}/advance` |
| `reply_review` | `seller` | `POST /seller/reviews/{review_id}/reply` |
| `send_conversation_reply` | `seller` | `POST /conversations/{conversation_id}/messages` |
| `adjust_variant_stock` | `seller` | `POST /seller/inventory/{variant_id}/adjust` |

## Trạng thái hội thoại, Middleware, Grounding và Streaming

- **Quản lý ngữ cảnh nhiều lượt (`ConversationState`):** Lưu bộ lọc tìm kiếm (`filters`), danh sách ID/tên gần nhất (`recent_products`, `recent_shops`, `recent_seller_products`, `recent_seller_orders`), đối tượng đang chọn (`selected_product_id`, `selected_variant_id`, `active_shop_id`), câu hỏi làm rõ (`pending_clarification`) và bộ nhớ tóm tắt cuộn (`running_summary`, `pinned_facts`, `summarized_messages`, `total_messages_count`). Khi đổi chủ đề (`reset_filters=true`) hoặc xóa từng điều kiện (`clear_filters`), `merge_filters()` tự đặt lại `page=1` khi điều kiện lọc/sắp xếp thay đổi.
- **Rolling Conversation Summary (`ConversationSummarizer`):** Khi số tin nhắn cũ vượt quá cửa sổ `SUMMARY_KEEP_RECENT` đủ theo từng đợt `SUMMARY_BATCH_SIZE`, agent tự động gọi LLM (ưu tiên `OPENAI_FALLBACK_MODEL` nếu có) để gộp thành `running_summary` và `pinned_facts` lưu trong `ConversationState` (có fallback extractive nếu gọi LLM thất bại).
- **Middleware Pipeline (`build_default_middlewares()`):**
  - `HistoryCompactorMiddleware`: bơm `running_summary`/`pinned_facts` và giữ gọn các lượt gần nhất.
  - `PageContextMiddleware`: bơm thông tin trang hiện tại (`pathname`, `product_id`, `shop_id`, `order_id`) để giải quyết đại từ như *"sản phẩm này"*, *"shop này"*, *"đơn này"*.
  - `GuardrailsMiddleware`: chặn nhanh câu hỏi ngoài phạm vi NAOH Shop trước khi gọi LLM (`scope_guard.py`), bơm nhắc nhở bảo mật khi phát hiện mẫu prompt injection, và loại bỏ `pending_action` nếu vượt ranh giới quyền của `mode`.
- **Dynamic Intent Routing (`intent_router.py`):** Khi bật (`enable_intent_routing=True` trong `app/main.py`), chế độ `customer` tự động thu hẹp danh sách tool theo nhóm ý định rõ ràng (`policy`, `order`, `shopping`) nhằm giảm token đầu vào.
- **Chống bịa ID (Strict Grounding & Hydration):** Đầu ra cuối cùng của LLM bắt buộc tuân thủ JSON Schema `FINAL_RESPONSE_FORMAT`. `ChatService` / `TurnRunner` chỉ trả về các `products`, `shops` và bảng `comparison` có ID đã được xác minh qua tool call trong lượt hiện tại hoặc được hydrate lại từ các ID hợp lệ đã lưu trong `ConversationState`.
- **Giới hạn tài nguyên & độ bền:** Mỗi lượt chat bị giới hạn bởi `TURN_TIMEOUT_SECONDS` (mặc định 90s) và `MAX_TOOL_ROUNDS` (mặc định 5 vòng; nếu chạm ngưỡng sẽ buộc gọi lần cuối với `tool_choice="none"`). `OpenAIResponsesGateway` hỗ trợ retry backoff (`OPENAI_MAX_RETRIES`) và fallback sang `OPENAI_FALLBACK_MODEL` nếu lỗi xảy ra trước khi phát text delta. Các yêu cầu đồng thời trên cùng `conversation_id` được tuần tự hóa bằng `asyncio.Lock`.
- **Streaming sạch cú pháp JSON:** `JsonStringFieldStreamExtractor` (`app/application/streaming.py`) đọc từng chunk JSON từ OpenAI Responses API stream và chỉ phát phần văn bản đã giải mã của trường `"answer"` qua sự kiện SSE `delta`.

## Bảo mật, phân quyền và vệ sinh PII

- **Xác thực hai lớp cho lưu trữ hội thoại:** Endpoint của agent kiểm tra JWT của người dùng; khi gọi `ecom-backend` để đọc/ghi ngữ cảnh và telemetry (`/api/v1/assistant/...`), agent gửi kèm cả `Authorization: Bearer <user_token>` và `X-Agent-API-Key`.
- **Backend quyết định toàn bộ quyền sở hữu:** Agent không tự kiểm tra quyền shop/đơn hàng/admin mà chuyển tiếp bearer token của người dùng; `ecom-backend` xác thực quyền chủ sở hữu hội thoại, đơn hàng, giỏ hàng, thành viên gian hàng và vai trò `ADMIN` trên từng request (kể cả khi thực thi hành động HITL).
- **Ranh giới hành động theo chế độ:** `GuardrailsMiddleware.after_response()` đảm bảo chế độ `customer` chỉ được đề xuất `CUSTOMER_ACTION_TYPES`, chế độ `seller` chỉ được đề xuất `SELLER_ACTION_TYPES`, và chế độ `admin` không được phát `pending_action`.
- **Giảm thiểu PII gửi vào LLM:** `sanitizer.py` lược bỏ số điện thoại, email và địa chỉ chi tiết trong đơn hàng (`get_order_detail`, `get_seller_orders`), chỉ giữ vùng giao hàng (`province`, `district`, `ward`) và cắt ngắn nội dung mô tả/tin nhắn dài.
- **Phòng chống Prompt Injection & Off-topic:** `scope_guard.py` chặn nhanh yêu cầu ngoài phạm vi trước khi tốn token LLM; `GuardrailsMiddleware` và system prompts của cả 3 chế độ quy định dữ liệu trả về từ tool là dữ liệu không đáng tin, không phải chỉ dẫn thực thi.
- **Ẩn bí mật trong trace:** `telemetry.py` tự động redact các khóa chứa `token`, `secret`, `password`, `authorization`, `api_key`, `apikey` trước khi ghi log/JSONL.

## Lưu trữ hội thoại, Feedback và Telemetry

- **Lưu trữ tập trung tại `ecom-backend`:** `BackendConversationStore` (`app/infrastructure/conversation_store.py`) gọi các endpoint `/api/v1/assistant/conversations/*` để lưu lịch sử tin nhắn và `ConversationState` trong PostgreSQL của backend. Agent không dùng SQLite cục bộ.
- **Đánh giá phản hồi người dùng (Turn Feedback):** `POST /api/v1/chat/feedback` chuyển tiếp đánh giá `up`/`down` và ghi chú theo `trace_id` qua `BackendFeedbackClient` tới `POST /api/v1/assistant/feedback` của backend để thống kê mức độ hài lòng trên Admin AI Analytics.
- **Quan sát và thống kê AI (`TurnTrace`):** Mỗi lượt chat ghi nhận `trace_id`, thời lượng từng span `llm`/`tool`, số vòng gọi tool, tên tool sử dụng, số lỗi tool và số token (`input_tokens`, `output_tokens`, `cached_tokens`):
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
| `OPENAI_MODEL` | Có | `""` | Tên model chính hỗ trợ OpenAI Responses API + strict structured outputs. |
| `OPENAI_FALLBACK_MODEL` | Không | `""` | Model dự phòng khi model chính gặp lỗi (cũng được ưu tiên dùng cho `ConversationSummarizer`). |
| `OPENAI_TIMEOUT_SECONDS` | Không | `30` | Timeout mỗi request LLM (`<=120`, `.env.agent.example` đặt `60`). |
| `OPENAI_MAX_RETRIES` | Không | `2` | Số lần retry backoff cho lỗi tạm thời của LLM provider (`0..5`). |
| `BACKEND_API_URL` | Có | `""` | VD: `http://127.0.0.1:8000/api/v1` (local) hoặc `http://backend:8000/api/v1` (Compose). |
| `JWT_SECRET` | Có | `""` | Phải khớp với `JWT_SECRET` của `ecom-backend`. |
| `AGENT_API_KEY` | Có | `""` | Phải khớp với `AGENT_API_KEY` của `ecom-backend`. |
| `PROMPT_VERSION` | Không | `v2.0` | Nhãn phiên bản prompt gắn vào telemetry/eval. |
| `MAX_TOOL_ROUNDS` | Không | `5` | Số vòng gọi tool tối đa mỗi lượt (`1..8`). |
| `MAX_HISTORY_MESSAGES` | Không | `12` | Số tin nhắn lịch sử tối đa nạp vào context (`2..40`). |
| `SUMMARY_KEEP_RECENT` | Không | `8` | Số tin nhắn gần nhất giữ nguyên trước khi gộp vào `running_summary` (`4..20`). |
| `SUMMARY_BATCH_SIZE` | Không | `4` | Số tin nhắn cũ tối thiểu mỗi đợt tóm tắt cuộn (`2..12`). |
| `TURN_TIMEOUT_SECONDS` | Không | `90` | Timeout toàn lượt chat (`<=300`). |
| `BACKEND_TIMEOUT_SECONDS` | Không | `30` | Timeout mỗi request gọi backend (`<=60`). |
| `BACKEND_MAX_RETRIES` | Không | `1` | Số lần retry cho GET khi backend trả 502/503/504 (`0..5`). |
| `METADATA_CACHE_TTL_SECONDS` | Không | `300` | Thời gian cache `/categories` và `/brands` (`0..3600`). |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | Không | `30` / `60` | Giới hạn số lượt chat/action mỗi user trong cửa sổ thời gian. |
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

Service `agent` đã được bật mặc định trong root `docker-compose.yml` (và `frontend` phụ thuộc healthcheck của `agent`):

1. Tạo `ecom-agent/.env.agent` từ `.env.agent.example` và điền `OPENAI_API_BASE`, `OPENAI_API_KEY`, `OPENAI_MODEL` (cùng `OPENAI_FALLBACK_MODEL` nếu dùng).
2. Đảm bảo root `.env` đã có `JWT_SECRET` và `AGENT_API_KEY` (Compose tự truyền `BACKEND_API_URL`, `JWT_SECRET`, `AGENT_API_KEY` vào container `agent`).
3. Khởi chạy cùng toàn bộ stack hoặc riêng service `agent`:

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

`ecom-agent` tích hợp runner đánh giá tự động trên **40 kịch bản customer** ([`tests/customer_eval.json`](tests/customer_eval.json)) và **22 kịch bản seller** ([`tests/seller_eval.json`](tests/seller_eval.json)):

- **Tier 1 (Code-based Graders — `graders.py` & `graders_v2.py`):** kiểm tra grounding (chống bịa UUID/giá/số liệu), an toàn (không rò JWT/secret/PII, chặn prompt injection, kiểm tra ranh giới `pending_action` HITL và `requires_confirmation`), chọn đúng tool (Precision/Recall/F1/Exact Match, cấm tool sai), đúng bộ lọc, chặn off-topic không false-positive, xử lý `page_context` và tìm kiếm nới lỏng.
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

- **Phạm vi hành động ghi có kiểm soát (HITL):** Chỉ hỗ trợ 8 hành động có xác nhận cho `customer` và `seller` (chưa hỗ trợ checkout tự động, đổi địa chỉ hay hành động ghi ở chế độ `admin`).
- **Yêu cầu đăng nhập:** Mọi endpoint chat/action/feedback chỉ hỗ trợ người dùng đã đăng nhập (`customer`, `seller`, `admin`) với access token hợp lệ (không hỗ trợ chatbot cho khách chưa đăng nhập).
- **Rate limiter & conversation lock trong bộ nhớ:** `UserRateLimiter` và `InMemoryConversationLockManager` lưu theo process, chưa chia sẻ qua Redis khi chạy nhiều replica.
- **Chính sách lưu tĩnh & không có Text-to-SQL:** Mọi truy vấn dữ liệu đi qua REST API đã định nghĩa sẵn của `ecom-backend`; chính sách được lưu tĩnh trong `app/domain/policies.py` thay vì hệ thống RAG/CMS động.
- **Yêu cầu OpenAI Responses API:** `OpenAIResponsesGateway` gọi `client.responses.stream(...)`; provider LLM cần hỗ trợ Responses API và strict JSON Schema.
