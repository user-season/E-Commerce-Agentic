# NAOH — Nền tảng Thương mại Điện tử Đa nhà bán tích hợp Agent AI & MLOps

**NAOH** là hệ thống sàn thương mại điện tử đa nhà bán (*multi-vendor marketplace*) được thiết kế theo kiến trúc hướng dịch vụ gồm 4 ứng dụng chính (**Frontend SPA React**, **Commerce Backend FastAPI**, **AI Assistant Service** dùng LLM tool-calling theo cơ chế **Human-in-the-Loop**, và **Recommendation Service** tích hợp **pipeline MLOps**), kết hợp **Tìm kiếm lai ngữ nghĩa (Hybrid Search: SQL Keyword + pgvector RRF)** được tối ưu bằng **Query Embedding Cache (TTL-LRU + Singleflight)** và **HTTP Connection Pooling**.

Dự án được xây dựng trong khuôn khổ Khóa luận Tốt nghiệp (IUH). Tài liệu này mô tả **chi tiết và bám sát mã nguồn, cấu hình và kết quả thực nghiệm hiện tại** trong repository; các hạng mục chưa triển khai được tách riêng rõ ràng tại mục [Giới hạn hiện tại và backlog](#12-giới-hạn-hiện-tại-và-backlog).

---

## Mục lục

- [1. Tổng quan hệ thống](#1-tổng-quan-hệ-thống)
- [2. Kiến trúc tổng thể & Giao tiếp dịch vụ](#2-kiến-trúc-tổng-thể--giao-tiếp-dịch-vụ)
  - [2.1 Sơ đồ kiến trúc tổng thể](#21-sơ-đồ-kiến-trúc-tổng-thể)
  - [2.2 Ranh giới trách nhiệm và vùng tin cậy](#22-ranh-giới-trách-nhiệm-và-vùng-tin-cậy)
  - [2.3 Danh sách dịch vụ trong Docker Compose](#23-danh-sách-dịch-vụ-trong-docker-compose)
- [3. Mô tả chi tiết các phân hệ](#3-mô-tả-chi-tiết-các-phân-hệ)
  - [3.1 Giao diện người dùng (`ecom-frontend`)](#31-giao-diện-người-dùng-ecom-frontend)
  - [3.2 Backend thương mại & Assistant Gateway (`ecom-backend`)](#32-backend-thương-mại--assistant-gateway-ecom-backend)
  - [3.3 Tìm kiếm lai ngữ nghĩa, Embedding Worker & Tối ưu Cache/Pool](#33-tìm-kiếm-lai-ngữ-nghĩa-embedding-worker--tối-ưu-cachepool)
  - [3.4 Trợ lý AI đa vai trò & Cơ chế HITL (`ecom-agent`)](#34-trợ-lý-ai-đa-vai-trò--cơ-chế-hitl-ecom-agent)
  - [3.5 Hệ gợi ý sản phẩm & Vòng đời MLOps (`ecom-recommendation`)](#35-hệ-gợi-ý-sản-phẩm--vòng-đời-mlops-ecom-recommendation)
- [4. Thiết kế cơ sở dữ liệu và lưu trữ](#4-thiết-kế-cơ-sở-dữ-liệu-và-lưu-trữ)
- [5. Kết quả đánh giá và benchmark thực nghiệm](#5-kết-quả-đánh-giá-và-benchmark-thực-nghiệm)
- [6. Công nghệ sử dụng](#6-công-nghệ-sử-dụng)
- [7. Cấu trúc repository](#7-cấu-trúc-repository)
- [8. Yêu cầu và cấu hình môi trường](#8-yêu-cầu-và-cấu-hình-môi-trường)
- [9. Khởi chạy hệ thống](#9-khởi-chạy-hệ-thống)
  - [9.1 Khởi chạy bằng Docker Compose](#91-khởi-chạy-bằng-docker-compose)
  - [9.2 Chạy local không dùng Docker](#92-chạy-local-không-dùng-docker)
- [10. Tài khoản và luồng demo](#10-tài-khoản-và-luồng-demo)
- [11. Kiểm thử và CI](#11-kiểm-thử-và-ci)
- [12. Giới hạn hiện tại và backlog](#12-giới-hạn-hiện-tại-và-backlog)
- [13. Tài liệu chi tiết & Tài liệu tham khảo](#13-tài-liệu-chi-tiết--tài-liệu-tham-khảo)

---

## 1. Tổng quan hệ thống

NAOH giải quyết đồng thời bốn bài toán liên kết chặt chẽ trong một sàn thương mại điện tử đa nhà bán:

1. **Vận hành sàn TMĐT đa nhà bán (`ecom-backend` + `ecom-frontend`):** Hỗ trợ đầy đủ 4 vai trò (`Guest`, `Customer`, `Seller`, `Admin`) với mô hình đơn hàng tách cấp `orders` (đơn tổng của khách) → `shop_orders` (đơn thực hiện theo từng gian hàng) → `order_items` (ảnh chụp SKU/giá/thuộc tính tại thời điểm đặt), quản lý tồn kho có giữ chỗ (`quantity_on_hand` / `quantity_reserved`), khóa hàng chống tranh chấp khi checkout (`SELECT ... FOR UPDATE`), báo giá có `quote_token` và khóa chống lặp `idempotency_key`.
2. **Tìm kiếm lai ngữ nghĩa cho tiếng Việt (`Hybrid Search` + `embedding-worker`):** Kết hợp tìm kiếm từ khóa SQL với tìm kiếm vector ngữ nghĩa trên **PostgreSQL `pgvector` (chỉ mục HNSW)** thông qua thuật toán **Reciprocal Rank Fusion (RRF, $k=60$)**; được tăng tốc bằng **Query Embedding Cache (TTL-LRU + chuẩn hóa Unicode NFC + Singleflight)** và **HTTP Connection Pooling** để cắt mạnh độ trễ khi lọc lặp và truy vấn đồng thời.
3. **Trợ lý AI đa vai trò có kiểm soát (`ecom-agent`):** Hoạt động theo 3 chế độ quyền hạn (`customer`, `seller`, `admin`) trên nền **OpenAI Responses API** với strict JSON Schema tool calling, middleware pipeline, dynamic intent routing, tóm tắt hội thoại cuộn (*rolling summary*), streaming SSE theo thời gian thực và ràng buộc chống ảo giác (*strict grounding*). Mọi thao tác ghi dữ liệu đều đi qua cơ chế **Human-in-the-Loop (HITL)** yêu cầu người dùng xác nhận tường minh trên giao diện trước khi thực thi bằng chính JWT của họ.
4. **Gợi ý sản phẩm giải thích được tích hợp MLOps (`ecom-recommendation`):** Học thuần túy từ lịch sử mua đã giao thành công (`DELIVERED`) và metadata catalog — không phụ thuộc clickstream — kết hợp **Co-purchase** (`support`/`confidence`/`lift`) và **Content Similarity** (`TF-IDF + Cosine`). Toàn bộ vòng đời gồm xuất dataset snapshot (JSON / staged Parquet), hàng đợi huấn luyện chạy trên worker độc lập, lưu trữ artifact theo phiên bản trên **MinIO**, đánh giá offline chống rò rỉ theo thời gian (**chronological 80/20 split**), quản lý registry và kích hoạt/rollback tường minh từ trang quản trị.

---

## 2. Kiến trúc tổng thể & Giao tiếp dịch vụ

### 2.1 Sơ đồ kiến trúc tổng thể

![Kiến trúc tổng thể hệ thống NAOH](docs/diagrams/system-architecture/naoh-system-architecture-preview.png)

*Xem chi tiết: [PNG độ phân giải cao (4200×2550)](docs/diagrams/system-architecture/naoh-system-architecture.png) · [SVG vector](docs/diagrams/system-architecture/naoh-system-architecture.svg) · [File draw.io](docs/diagrams/system-architecture/naoh-system-architecture.drawio) · [Mô tả sơ đồ](docs/diagrams/system-architecture/README.md).*

> Ghi chú định tuyến giao diện: Trên `ecom-frontend`, các lệnh gọi hội thoại và thực thi hành động HITL đi qua **Backend Assistant Gateway** (`/api/v1/assistant/chat/*`) và phản hồi đánh giá đi qua `/api/v1/assistant/feedback` để `ecom-backend` xác thực vai trò từ cơ sở dữ liệu trước khi chuyển tiếp tới `ecom-agent`. Vite dev server đồng thời cấu hình proxy `/agent -> AGENT_PROXY_TARGET` cho nhu cầu phát triển trực tiếp.

### 2.2 Ranh giới trách nhiệm và vùng tin cậy

- **Không kết nối chéo cơ sở dữ liệu:** Chỉ `ecom-backend` (và `embedding-worker` thuộc cùng mã nguồn) kết nối vào Commerce PostgreSQL. Cả `ecom-agent` và `ecom-recommendation` chỉ trao đổi dữ liệu thông qua hợp đồng HTTP có xác thực.
- **Backend là nguồn chân lý về phân quyền và tồn kho sống:**
  - `ecom-backend` kiểm tra vai trò (`CUSTOMER`, `SELLER`, `ADMIN`) trực tiếp từ DB tại Assistant Gateway trước khi chuyển tiếp sang `ecom-agent`, đồng thời xác thực quyền sở hữu đơn hàng, giỏ hàng, gian hàng và hội thoại trên mọi lời gọi tool và thao tác HITL.
  - Khi phục vụ gợi ý, `ecom-recommendation` chỉ nhận danh sách `purchased_product_ids` (không nhận PII trực tiếp của khách hàng) và trả về danh sách ứng viên; `ecom-backend` luôn tái kiểm tra trạng thái duyệt sản phẩm, trạng thái shop và tồn kho khả dụng hiện hành trước khi hiển thị.
- **Xác thực nhiều lớp giữa các dịch vụ:**
  - Người dùng ↔ Backend: Bearer JWT access token (HS256) + `httpOnly` `refresh_token` cookie xoay vòng theo DB + kiểm tra `Origin` trên `/refresh` và `/logout`.
  - Agent ↔ Backend (lưu hội thoại/telemetry nội bộ): Yêu cầu đồng thời `Authorization: Bearer <user_token>` và header `X-Agent-API-Key`.
  - Backend ↔ Recommendation: Header `X-API-Key` (tối thiểu 32 ký tự); các endpoint health công khai riêng biệt.

### 2.3 Danh sách dịch vụ trong Docker Compose

File [`docker-compose.yml`](docker-compose.yml) định nghĩa đầy đủ 10 service (với healthcheck và health-gated dependencies):

| Service | Cổng host mặc định | Image / Build | Vai trò & ghi chú vận hành |
|---|---:|---|---|
| `postgres` | `127.0.0.1:5432` (`POSTGRES_PORT`) | `pgvector/pgvector:pg15` | CSDL nghiệp vụ thương mại + extension `vector` (`product_embeddings`). Volume `ecommerce_data`. |
| `recommendation-postgres` | `127.0.0.1:5433` (`RECOMMENDATION_POSTGRES_PORT`) | `postgres:15` | CSDL metadata riêng cho MLOps (`datasets`, `jobs`, `models`, `deployments`, `heartbeats`). Volume `recommendation_postgres_data`. |
| `minio` | `127.0.0.1:9000` (API), `9001` (Console) | `quay.io/minio/aistor/minio` | Object storage lưu dataset snapshots và model artifacts. Cần file `./infra/minio/minio.license` (mount read-only). Volume `minio_data`. |
| `minio-init` | — | `quay.io/minio/aistor/mc` | Job chạy một lần (`restart: "no"`): tạo bucket `recommendation-artifacts`, tạo user ứng dụng và gắn IAM policy `recommendation-artifact-rw`. |
| `recommendation` | `127.0.0.1:8001` | `./ecom-recommendation` | FastAPI Recommendation API (`/docs`, `/api/v1/health/live`, `/api/v1/health/ready`). Chạy chế độ `STORAGE_BACKEND=minio`, `TRAINING_EXECUTION=worker`. |
| `recommendation-worker` | — | `./ecom-recommendation` | Worker nền (`python -m app.infrastructure.worker`) nhận job từ `recommendation-postgres`, huấn luyện và ghi artifact lên MinIO. |
| `backend` | `127.0.0.1:8000` (`API_PORT`) | `./ecom-backend` | Tự chạy `python -m alembic upgrade head` trước khi khởi động Uvicorn. Health: `/health` (live), `/ready` (DB check). |
| `embedding-worker` | — | `./ecom-backend` | Worker nền (`app.modules.catalog.embedding_worker --interval 1`) tự động nhúng vector cho các sản phẩm đã duyệt còn thiếu/cập nhật. |
| `agent` | `127.0.0.1:8002` | `./ecom-agent` | FastAPI AI Assistant service (`/docs`, `/health`), đọc cấu hình LLM từ `ecom-agent/.env.agent` và nhận `BACKEND_API_URL`, `JWT_SECRET`, `AGENT_API_KEY` từ root `.env`. |
| `frontend` | `127.0.0.1:5173` | `node:22-alpine` | Chạy `npm ci` và Vite dev server; phụ thuộc healthcheck của `agent`. |

> Các cổng host mặc định được bind trên `127.0.0.1` để chỉ cho phép truy cập cục bộ. Kiểm tra `.env` và [`docker-compose.yml`](docker-compose.yml) nếu cần đổi cổng hoặc expose trong môi trường thử nghiệm.

---

## 3. Mô tả chi tiết các phân hệ

### 3.1 Giao diện người dùng (`ecom-frontend`)

Ứng dụng SPA xây dựng bằng **React 19**, **TypeScript**, **Vite 6** và **React Router 7**, tổ chức theo miền tính năng (`src/features/`), trang theo vai trò (`src/pages/`), lớp gọi API (`src/lib/api/`) và route guard (`RequireAuth`, `RequireCustomerAuth`, `RequireSellerAuth`, `RequireAdminAuth`):

- **Cổng khách hàng & công khai:** Trang chủ, danh sách & tìm kiếm sản phẩm (bộ lọc danh mục, thương hiệu, giá, rating, lượt bán, thuộc tính, tồn kho, sắp xếp), chi tiết sản phẩm & chọn biến thể SKU, danh sách & tìm kiếm gian hàng, giỏ hàng, thanh toán COD, trang xác nhận đơn, khu vực tài khoản (địa chỉ, wishlist, cửa hàng theo dõi, lịch sử đơn, đánh giá, thông báo, nhắn tin với shop).
- **Đăng nhập / Đăng ký:** Hỗ trợ tài khoản mật khẩu và nút đăng nhập Google (`GoogleAuthButton` kết nối `GET /api/v1/auth/providers` và `POST /api/v1/auth/google` khi cấu hình `GOOGLE_CLIENT_ID`).
- **Kênh người bán (Seller Center):** Đăng ký mở shop, tổng quan KPI & biểu đồ doanh thu (`SellerRevenueChart`), quản lý sản phẩm/SKU/tồn kho & cảnh báo tồn thấp, xử lý đơn hàng theo từng trạng thái, trả lời đánh giá, hộp thư nhắn tin khách hàng, chế độ nghỉ bán và mời thành viên shop.
- **Trang quản trị (Admin Panel):** Dashboard tổng quan toàn sàn, duyệt hồ sơ seller và kiểm duyệt sản phẩm, quản lý danh mục/thương hiệu/người dùng/gian hàng/đơn hàng, tra cứu & xuất CSV audit log, **Admin AI Analytics** (`/admin/ai-analytics` — tổng quan lượt hỏi, độ trễ, token, tỷ lệ hài lòng và chi tiết từng lượt), và **Admin Recommendation MLOps** (`/admin/recommendation` — trích xuất dataset, gửi/theo dõi training job, xem chỉ số đánh giá offline, kích hoạt và rollback phiên bản mô hình).
- **Trợ lý AI tích hợp (`ChatWidget`):**
  - Tự động xác định các chế độ được phép theo vai trò tài khoản (`customer` cho mọi user đăng nhập; thêm `seller` khi có role `SELLER`; thêm `admin` khi có role `ADMIN`) và cho phép chuyển chế độ ngay trên thanh tiêu đề widget.
  - Tự động trích xuất `page_context` (`pathname`, `product_id`, `shop_id`, `order_id`) từ URL hiện tại để trợ lý hiểu ngữ cảnh màn hình đang xem.
  - Hỗ trợ **SSE Streaming** hiển thị trạng thái đang gọi tool và từng đoạn văn bản câu trả lời theo thời gian thực, render thẻ sản phẩm/cửa hàng, bảng so sánh, bộ lọc đang áp dụng, **thẻ xác nhận hành động HITL (`ChatActionCard`)**, nút đánh giá phản hồi `up`/`down` và quản lý lịch sử hội thoại.

### 3.2 Backend thương mại & Assistant Gateway (`ecom-backend`)

Backend FastAPI tổ chức theo kiến trúc phân hệ nghiệp vụ trong `ecom-backend/app/modules/` và mount toàn bộ 15 router dưới tiền tố `/api/v1` tại [`ecom-backend/app/api/router.py`](ecom-backend/app/api/router.py):

#### Hành vi API theo 4 vai trò

| Vai trò | Hành vi đã triển khai trong backend |
|---|---|
| **Guest** | Tra cứu danh mục (`/categories`), thương hiệu (`/brands`), sản phẩm (`/products` hỗ trợ tìm kiếm từ khóa & hybrid search, lọc giá/brand/rating/lượt bán/thuộc tính/tồn kho/shop, sắp xếp, phân trang), chi tiết sản phẩm & biến thể, cửa hàng (`/shops`, `/shops/search`, `/shops/{id}`), tóm tắt đánh giá, gợi ý theo sản phẩm (`/recommendations/products/{id}`, `/recommendations/items`); đăng ký, đăng nhập mật khẩu và đăng nhập Google (`/auth/providers`, `/auth/google`). |
| **Customer** | Đổi mật khẩu, làm mới/thu hồi phiên (`httpOnly refresh_token` cookie rotation & `logout`); sổ địa chỉ, danh sách yêu thích (`wishlists`), cửa hàng theo dõi (`followed-shops`); giỏ hàng (`/cart`, `/cart/items`); báo giá và đặt hàng COD từ giỏ hoặc mua trực tiếp (`/checkout/quote`, `/checkout`, `/checkout/direct/quote`, `/checkout/direct`) có `quote_token` & `idempotency_key`; xem/hủy đơn theo điều kiện trạng thái, xác nhận đã nhận hàng; gửi đánh giá xác thực cho sản phẩm đã giao; nhắn tin REST với gian hàng và quản lý thông báo in-app; nhận gợi ý cá nhân hóa (`/recommendations/customer/me`) kèm fallback sản phẩm bán chạy đã giao. |
| **Seller** | Nộp & theo dõi hồ sơ mở shop (`/seller-applications`); quản lý gian hàng (chế độ nghỉ bán, mời thành viên); quản lý sản phẩm/SKU/ảnh và gửi kiểm duyệt; điều chỉnh tồn kho và truy vấn cảnh báo tồn thấp (`/seller/inventory/shops/{id}/low-stock`); xem KPI/analytics gian hàng (`/seller/shops/{id}/analytics`); xem, chuyển tiến độ (`advance`) và hủy `shop_orders`; trả lời đánh giá và trao đổi tin nhắn với khách hàng. |
| **Admin** | Phê duyệt/từ chối hồ sơ seller và sản phẩm chờ duyệt; quản lý danh mục, thương hiệu, trạng thái tài khoản & gian hàng; tra cứu chi tiết user/shop/sản phẩm/đơn hàng; dashboard toàn sàn (`/admin/dashboard`), giám sát sức khỏe toàn cụm dịch vụ (`/admin/system/health`), thống kê AI Assistant (`/admin/ai/overview`, `/admin/ai/turns`), audit log có lọc và xuất CSV (`/admin/audit-logs/export`); điều hành đầy đủ vòng đời MLOps gợi ý (tạo/xóa dataset extraction, gửi/đồng bộ training job, xem/xóa model, kích hoạt/rollback active deployment). |

#### Cơ chế độ tin cậy giao dịch, tồn kho & bảo mật

- **Tách đơn đa nhà bán & ảnh chụp giao dịch:** Một lần thanh toán của khách tạo 1 bản ghi `orders` chứa nhiều `shop_orders` (mỗi shop một đơn thực hiện độc lập). Tên sản phẩm, SKU, đơn giá và thuộc tính được chụp cứng vào `order_items` để lịch sử giao dịch không bị sai lệch khi seller sửa catalog về sau.
- **Chống bán vượt tồn & chống đặt lặp:** Toàn bộ tiền tệ dùng `NUMERIC(18,2)` / `Decimal`. Khi checkout, backend kiểm tra `quote_token` (phát hiện thay đổi giá/tồn kho so với lúc báo giá), kiểm tra `idempotency_key` (chống tạo trùng đơn khi gửi lại request), khóa bản ghi tồn kho trên PostgreSQL bằng `SELECT ... FOR UPDATE`, tăng `quantity_reserved` lúc đặt, trừ kho thực khi giao hàng (`SHIPPED`) và giải phóng giữ chỗ nếu đơn bị hủy.
- **Bảo mật xác thực:** Mật khẩu băm bằng **Argon2id**; access token JWT HS256 ngắn hạn kết hợp refresh token lưu hash trong DB (`refresh_sessions`) có xoay vòng và thu hồi; endpoint `/auth/refresh` và `/auth/logout` kiểm tra header `Origin` khớp `CORS_ORIGINS`; hỗ trợ liên kết tài khoản OAuth Google qua bảng `auth_accounts`.
- **Backend Assistant Gateway (`app/modules/assistant/gateway_router.py`):** Mọi yêu cầu chat (`/api/v1/assistant/chat/messages`, `/messages/stream`, `/conversations*`, `/actions/execute`) đều đi qua gateway này để xác thực role trực tiếp trong PostgreSQL (`_ensure_mode_allowed`, `_ensure_action_allowed`) trước khi proxy JSON/SSE sang `ecom-agent` qua một `httpx.AsyncClient` dùng chung (`max_connections=50`, `max_keepalive_connections=20`, `keepalive_expiry=30.0s`), đóng sạch khi FastAPI `lifespan` kết thúc.

<details>
<summary><strong>Xem sơ đồ tuần tự các luồng nghiệp vụ Commerce cốt lõi (Phiên đăng nhập, Giao nhận đơn, Nhắn tin khách–shop)</strong></summary>

#### Làm mới phiên và đăng xuất
![Sơ đồ tuần tự làm mới phiên và đăng xuất](docs/diagrams/sequence-merged/hinh_4_13.png)

#### Người bán giao hàng và khách hàng xác nhận nhận hàng
![Sơ đồ tuần tự giao hàng và xác nhận nhận hàng](docs/diagrams/sequence-merged/hinh_4_20.png)

#### Trao đổi tin nhắn giữa khách hàng và gian hàng
![Sơ đồ tuần tự trao đổi tin nhắn khách và shop](docs/diagrams/sequence-merged/hinh_4_23.png)

*Nguồn SVG/draw.io: [`docs/diagrams/sequence-merged/README.md`](docs/diagrams/sequence-merged/README.md).*
</details>

### 3.3 Tìm kiếm lai ngữ nghĩa, Embedding Worker & Tối ưu Cache/Pool

Để xử lý hiệu quả truy vấn tự nhiên tiếng Việt (như tìm theo công năng, đối tượng tặng quà, từ đồng nghĩa) mà vẫn giữ độ chính xác cho tên mã/thương hiệu, `ecom-backend` triển khai kiến trúc **Hybrid Search** trong `ecom-backend/app/modules/catalog/`:

1. **Lập chỉ mục vector nền (`embedding_worker.py`, `embedding_sync.py`, `embedding_models.py`):**
   - Migration `0014_pgvector_hybrid_search.py` bật extension `vector`, tạo bảng `product_embeddings` lưu vector `vector(1536)` (mặc định model `qwen/qwen3-embedding-8b` qua OpenRouter hoặc endpoint OpenAI-compatible) và chỉ mục **HNSW (`vector_cosine_ops`)**.
   - `embedding-worker` poll PostgreSQL mỗi `1s` (batch tối đa `16` sản phẩm `approved` chưa có embedding, sai phiên bản model hoặc có `products.updated_at > product_embeddings.updated_at`), tính `content_hash` từ nội dung sản phẩm + danh mục + thương hiệu để bỏ qua gọi API nếu văn bản không đổi.
2. **Tìm kiếm lai RRF (`hybrid_search.py`):**
   - Khi `GET /api/v1/products?search=...&search_mode=hybrid`, backend chạy song song hai kênh ứng viên (pool `50` sản phẩm): tìm kiếm từ khóa SQL và tìm kiếm tương đồng cosine trên `pgvector` (ngưỡng cosine tối thiểu `0.20`).
   - Kết quả được hợp nhất bằng **Reciprocal Rank Fusion** với hằng số $k = 60$:
     $$\text{RRF}(d) = \sum_{r \in \{\text{keyword}, \text{vector}\}} \frac{1}{60 + \text{rank}_r(d)}$$
   - Mọi bộ lọc nghiệp vụ (`min_price`, `max_price`, `category_id`, `brand`, `min_rating`, `in_stock`, `attributes`, `shop_id`) và điều kiện hiển thị công khai được áp dụng nhất quán; nếu dịch vụ embedding không khả dụng hoặc timeout, hệ thống tự động **graceful fallback** về tìm kiếm từ khóa mà không làm lỗi request.
3. **Tối ưu độ trễ với Query Embedding Cache + Singleflight + Connection Pooling (`embedding_cache.py`, `embedding_client.py`):**
   - **`QueryEmbeddingCache`:** Cache TTL-LRU thread-safe trong tiến trình (`EMBEDDING_CACHE_MAX_ENTRIES=2048`, `EMBEDDING_CACHE_TTL_SECONDS=3600s`), chuẩn hóa chuỗi truy vấn tiếng Việt theo **Unicode NFC + lowercase + gộp khoảng trắng**, dùng khóa `(model, dimensions, normalized_query)` **độc lập với bộ lọc SQL** (nên thao tác đổi khoảng giá/sắp xếp/phân trang luôn trúng cache), lưu vector bất biến (`tuple[float, ...]`), áp dụng **Singleflight (`threading.Event`)** gom nhiều request trùng đồng thời thành 1 lời gọi upstream duy nhất, và **không cache lỗi** để tránh giữ kết quả hỏng.
   - **HTTP Connection Pooling & Tách timeout:** Tái sử dụng kết nối TCP/TLS qua `httpx.Client` chia sẻ (`max_connections=30`, `max_keepalive=15`, `keepalive_expiry=30s`); tách timeout **fail-fast `5.0s`** (`EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS`) cho luồng tìm kiếm trực tuyến khỏi timeout `30.0s` (`EMBEDDING_TIMEOUT_SECONDS`) của worker nền.

![Sơ đồ Query Embedding Cache, Singleflight và HTTP Connection Pooling](docs/diagrams/embedding-cache-pool/query-embedding-cache-pool.png)

*Xem chi tiết: [SVG vector](docs/diagrams/embedding-cache-pool/query-embedding-cache-pool.svg) · [Báo cáo benchmark chi tiết](docs/evaluations/embedding-cache-connection-pool-report.md).*

### 3.4 Trợ lý AI đa vai trò & Cơ chế HITL (`ecom-agent`)

`ecom-agent` là dịch vụ FastAPI độc lập cung cấp trải nghiệm hội thoại đa vai trò dựa trên **OpenAI Responses API** (`client.responses.stream`) với kiến trúc hướng an toàn (**Read-only Tool Loop + HITL Write Actions**):

![Kiến trúc dịch vụ AI Agent và cơ chế xác nhận HITL](docs/diagrams/agent-service/agent-service-architecture-preview.png)

*Xem chi tiết: [PNG độ phân giải cao (4200×3100)](docs/diagrams/agent-service/agent-service-architecture.png) · [SVG vector](docs/diagrams/agent-service/agent-service-architecture.svg) · [File draw.io](docs/diagrams/agent-service/agent-service-architecture.drawio) · [Mô tả kiến trúc Agent](docs/diagrams/agent-service/README.md).*

#### Luồng xử lý một lượt hội thoại

```text
ChatWidget -> ecom-backend (/api/v1/assistant/chat/*, kiểm tra Role DB) -> ecom-agent (:8002)
  1. Xác thực JWT HS256 + UserRateLimiter (mặc định 30 req / 60s)
  2. Tuần tự hóa cùng conversation_id bằng asyncio.Lock (InMemoryConversationLockManager)
  3. Tải lịch sử + ConversationState từ PostgreSQL qua ecom-backend (/api/v1/assistant/...)
  4. Chọn AgentProfile theo mode ("customer" | "seller" | "admin")
  5. Middleware Pre-LLM:
     - scope_guard (GuardrailsMiddleware): chặn nhanh câu hỏi ngoài phạm vi NAOH trước khi tốn token
     - HistoryCompactorMiddleware: bơm running_summary & pinned_facts, cắt gọn lịch sử cũ
     - PageContextMiddleware: bơm pathname / product_id / shop_id / order_id người dùng đang xem
     - GuardrailsMiddleware.before_turn(): phòng chống prompt injection
  6. Dynamic Intent Router: thu hẹp tập tool chế độ customer theo ý định (policy | order | shopping)
  7. Vòng lặp LLM <-> Tool (TurnRunner, tối đa MAX_TOOL_ROUNDS=5, TURN_TIMEOUT_SECONDS=90s):
     - OpenAIResponsesGateway: retry backoff + fallback sang OPENAI_FALLBACK_MODEL nếu lỗi trước stream
     - SSE streaming: phát event status -> delta (JsonStringFieldStreamExtractor lọc sạch trường "answer")
     - run_tool_batch: chạy song song (asyncio.gather) tool parallel_safe=True; chạy tuần tự search_products & propose_*
     - search_enhancer: tự nới lỏng truy vấn tiếng Việt khi search_products trả 0 kết quả
  8. Parse FINAL_RESPONSE_FORMAT (strict JSON) + Hydrate sản phẩm/shop/bảng so sánh từ UUID đã xác minh
  9. GuardrailsMiddleware.after_response(): cưỡng chế ranh giới pending_action theo mode
 10. ConversationSummarizer: cập nhật rolling summary & pinned_facts khi hội thoại vượt ngưỡng
 11. Lưu lượt hội thoại + TurnTrace telemetry về PostgreSQL qua ecom-backend (+ JSONL tùy chọn)
```

#### Ba chế độ hoạt động & Tập công cụ

Mọi tool đều khai báo qua Pydantic và sinh tự động thành OpenAI strict JSON Schema (`strict: true`, `additionalProperties: false`, toàn bộ trường trong `required`):

| Chế độ | Số lượng tool | Nhóm chức năng đọc dữ liệu (Read-only) | Hành động đề xuất HITL (`propose_*`) |
|---|---:|---|---|
| **`customer`** | **19** (15 đọc + 4 HITL) | Tìm kiếm/chi tiết/so sánh/đánh giá sản phẩm, tìm shop, metadata danh mục/hãng, gợi ý cá nhân & tương tự, giỏ hàng, đơn hàng & chi tiết đơn, sổ địa chỉ, báo giá checkout, wishlist, shop theo dõi, chính sách sàn. | `propose_add_to_cart`, `propose_toggle_wishlist`, `propose_follow_shop`, `propose_cancel_order` |
| **`seller`** | **17** (13 đọc + 4 HITL) | Danh sách gian hàng, hồ sơ seller, KPI analytics gian hàng, sản phẩm & chi tiết tồn kho SKU, cảnh báo tồn thấp, đơn hàng của shop, hộp thư & tin nhắn khách hàng, đọc đánh giá/tham khảo giá sàn/metadata, chính sách seller. | `propose_advance_order`, `propose_reply_review`, `propose_send_message`, `propose_adjust_stock` |
| **`admin`** | **12** (12 đọc ẩn PII, không có HITL) | KPI dashboard (`get_admin_dashboard`), sức khỏe hệ thống (`get_admin_system_health`), thống kê & nhật ký lượt AI (`get_admin_ai_analytics`, `get_admin_ai_turns`), hàng đợi & chi tiết kiểm duyệt (`get_admin_pending_products`, `get_admin_pending_seller_applications`, `get_admin_product_detail`), gian hàng & đơn hàng toàn sàn (`get_admin_shops`, `get_admin_shop_detail`, `get_admin_orders`), nhật ký quản trị (`get_admin_audit_logs`), tổng quan MLOps Recommendation (`get_admin_recommendation_overview`). | Không cho phép (chỉ đọc) |

#### Cơ chế Human-in-the-Loop (HITL), Chống ảo giác & Vệ sinh PII

- **Tách hoàn toàn thao tác ghi khỏi LLM:** Trong vòng lặp LLM, agent không bao giờ gọi endpoint ghi của backend. Tool `propose_*` chỉ gắn đối tượng `pending_action` (`requires_confirmation: true`) vào phản hồi; giao diện hiển thị thẻ xác nhận `ChatActionCard` và chỉ khi người dùng bấm **Xác nhận**, frontend mới gọi `POST /api/v1/assistant/chat/actions/execute` → `ActionExecutor` thực thi bằng chính JWT của người dùng.
- **Strict Grounding & Hydration:** `products`, `shops` và `comparison` trả về giao diện chỉ được dựng từ các UUID đã xuất hiện trong kết quả tool của lượt hiện tại hoặc trạng thái hội thoại đã xác minh; ngăn LLM bịa mã sản phẩm/giá.
- **Bảo vệ quyền riêng tư:** `sanitizer.py` lược bỏ SĐT, email và địa chỉ chi tiết trước khi đưa payload vào LLM (chỉ giữ tỉnh/quận/phường); `telemetry.py` tự động che khóa nhạy cảm (`token`, `secret`, `password`, `authorization`, `api_key`) trước khi xuất log/JSONL.
- **Khung đánh giá Hybrid 3 tầng (`app.eval.runner`):** Gồm **40 kịch bản customer** (`tests/customer_eval.json`) và **22 kịch bản seller** (`tests/seller_eval.json`), tích hợp **Tier 1** (deterministic code graders cho grounding, safety, HITL boundary, tool F1/filter `pass^k`, off-topic, page_context), **Tier 2** (cross-model LLM-as-a-Judge chấm `faithfulness`, `relevance_helpfulness`, `policy_tone`), **Tier 3** (xuất/chấm CSV human calibration ẩn danh) và **Release Gate**.

Xem tài liệu chuyên sâu tại [`ecom-agent/README.md`](ecom-agent/README.md).

<details>
<summary><strong>Xem sơ đồ tuần tự chi tiết của AI Agent (Hội thoại & Xác nhận HITL, Xử lý lỗi & Bảo toàn hội thoại)</strong></summary>

#### Hội thoại và xác nhận thao tác Agent (HITL)
![Sơ đồ tuần tự hội thoại và xác nhận thao tác Agent](docs/diagrams/sequence-merged/hinh_4_24.png)

#### Agent xử lý lỗi upstream và bảo toàn hội thoại
![Sơ đồ tuần tự Agent xử lý lỗi và bảo toàn hội thoại](docs/diagrams/sequence-merged/hinh_4_25.png)

*Nguồn SVG/draw.io: [`docs/diagrams/sequence-merged/README.md`](docs/diagrams/sequence-merged/README.md).*
</details>

### 3.5 Hệ gợi ý sản phẩm & Vòng đời MLOps (`ecom-recommendation`)

`ecom-recommendation` là dịch vụ gợi ý sản phẩm lai có thể giải thích được, tách rời hoàn toàn khỏi CSDL nghiệp vụ của backend và quản lý đầy đủ vòng đời dữ liệu – huấn luyện – đánh giá – triển khai:

![Luồng Recommendation MLOps và phục vụ gợi ý trực tuyến](docs/diagrams/recommendation-flow/recommendation-flow-preview.png)

*Xem chi tiết: [PNG độ phân giải cao (4800×3050)](docs/diagrams/recommendation-flow/recommendation-flow.png) · [SVG vector](docs/diagrams/recommendation-flow/recommendation-flow.svg) · [File draw.io](docs/diagrams/recommendation-flow/recommendation-flow.drawio) · [Mô tả luồng Recommendation](docs/diagrams/recommendation-flow/README.md).*

1. **Nguyên tắc dữ liệu (Purchase-only, không clickstream):**
   - Chỉ tính các dòng mua thuộc `shop_orders.status = 'DELIVERED'` (loại bỏ `PENDING`, `CONFIRMED`, `PROCESSING`, `SHIPPED`, `CANCELLED`).
   - Gom giỏ mua theo `orders.id` để giữ mối liên hệ sản phẩm mua cùng trên nhiều shop trong cùng một phiên checkout; quy mọi biến thể SKU về `product_id` cha và khử trùng lặp `(order_id, product_id)` trong cùng giỏ.
   - Không xuất tên, email, SĐT hay địa chỉ khách hàng sang snapshot huấn luyện (`user_id` chỉ dùng cho đánh giá offline theo dòng thời gian và không xuất hiện ở tầng phục vụ trực tuyến).
2. **Mô hình gợi ý lai (Hybrid Item-to-Item):**
   - **Co-purchase (Sản phẩm mua cùng):** Tính `pair_count`, `support`, `confidence` và `lift` trên các cặp sản phẩm xuất hiện trong cùng giỏ `DELIVERED`, lưu danh sách Top-N lân cận theo hai chiều.
   - **Content Similarity (Tương đồng nội dung):** Chuẩn hóa văn bản sản phẩm từ tên, mô tả, cây danh mục (`category_path`), thương hiệu và thuộc tính ổn định → biểu diễn **TF-IDF** → tính **Cosine Similarity** và lưu Top-N sản phẩm tương tự.
   - **Xếp hạng hợp nhất & Lý do giải thích:** Với danh sách `purchased_product_ids` của khách hàng, điểm ứng viên được tổng hợp theo:
     $$\text{final\_score}(c) = \alpha \cdot s_{\text{co-purchase}}(c) + \beta \cdot s_{\text{content}}(c)$$
     với mặc định $\alpha = 0.7$, $\beta = 0.3$ (chuyển sang content-only khi không có bằng chứng co-purchase dương), loại bỏ sản phẩm đã mua, phá hòa tất định theo UUID và trả về kèm nhãn giải thích (`frequently_bought_together`, `similar_content`) cùng `model_version`.
3. **Vòng đời MLOps end-to-end:**
   - **Trích xuất & Nạp dataset:** Admin khởi tạo job export từ `ecom-backend`; hỗ trợ upload JSON (`POST /api/v1/datasets`) và quy trình phân lô **Parquet staging** (`POST /datasets/staging` → `PUT /batches/{kind}/{index}` → `POST /finalize`). Dữ liệu được kiểm tra schema, timezone, tính duy nhất product ID, dải thời gian `source_range` (giới hạn tới 500.000 dòng mua và 200.000 sản phẩm).
   - **Huấn luyện bất đồng bộ trên Worker:** `POST /api/v1/training-jobs` ghi trạng thái hàng đợi vào `recommendation-postgres`; `recommendation-worker` độc lập nhận job, huấn luyện và xuất artifact phiên bản hóa (`artifact_schema_version: 1`) lên **MinIO** (hoặc file cục bộ ở chế độ dev).
   - **Đánh giá offline chống rò rỉ theo thời gian (`application/evaluation.py`):** Chia tập đơn hàng theo thứ tự thời gian (**80% train / 20% holdout**, giữ nguyên toàn bộ giỏ trong cùng một tập), đo `Hit Rate@K`, `Recall@K`, `NDCG@K` và `Catalog Coverage`, đối chiếu 4 chiến lược: *Delivered-sales Popularity baseline*, *Content-only*, *Co-purchase-only* và *Hybrid*.
   - **Model Registry, Activation tường minh & Rollback:** Huấn luyện thành công **không tự động kích hoạt** model. Admin kiểm tra chỉ số và kích hoạt tường minh (`PUT /api/v1/deployments/active`); nếu artifact lỗi, phiên bản cũ được giữ nguyên. Chọn lại một phiên bản hợp lệ trước đó thực hiện rollback tức thì. Endpoint `/api/v1/health/ready` chỉ trả `200` khi có model active hợp lệ.
   - **Phục vụ trực tuyến & Fallback:** Khi khách chưa có lịch sử giao thành công, không có model active (`503 model_unavailable`) hoặc ứng viên bị loại hết sau bước kiểm tra tồn kho/hiển thị sống, `ecom-backend` tự động chuyển về danh sách **phổ biến theo doanh số đã giao (`popularity_fallback`)** được gắn nhãn rõ ràng.

Xem tài liệu chuyên sâu tại [`ecom-recommendation/README.md`](ecom-recommendation/README.md).

<details>
<summary><strong>Xem sơ đồ tuần tự quy trình MLOps (Trích xuất Dataset & Huấn luyện mô hình trên Worker)</strong></summary>

#### Trích xuất và hoàn tất dataset snapshot (Parquet staging)
![Sơ đồ tuần tự trích xuất và hoàn tất dataset](docs/diagrams/sequence-merged/hinh_4_27.png)

#### Gửi tác vụ huấn luyện và theo dõi trạng thái worker
![Sơ đồ tuần tự huấn luyện và theo dõi tác vụ](docs/diagrams/sequence-merged/hinh_4_28.png)

*Nguồn SVG/draw.io: [`docs/diagrams/sequence-merged/README.md`](docs/diagrams/sequence-merged/README.md).*
</details>

---

## 4. Thiết kế cơ sở dữ liệu và lưu trữ

Hệ thống tách rõ 3 kho lưu trữ theo miền dữ liệu:

| Kho lưu trữ | Công nghệ | Phạm vi & Số lượng bảng | Quản lý schema |
|---|---|---|---|
| **Commerce DB** | PostgreSQL 15 + `pgvector` (`pgvector/pgvector:pg15`) | **40 bảng** nghiệp vụ: tài khoản/vai trò/`auth_accounts`/`refresh_sessions`, gian hàng & hồ sơ seller, danh mục/thương hiệu/sản phẩm/biến thể/ảnh/tồn kho, **`product_embeddings` (`vector(1536)` + HNSW)**, giỏ hàng, `orders`/`shop_orders`/`order_items`/thanh toán/vận chuyển, đánh giá & phản hồi, tin nhắn, thông báo, audit logs, hội thoại/telemetry/feedback AI, và lịch sử job export/train từ backend. | **14 Alembic revisions** (`0001_initial.py` → `0014_pgvector_hybrid_search.py`), tự động nâng cấp khi container `backend` khởi động. |
| **Recommendation Metadata DB** | PostgreSQL 15 (Compose) / SQLite (Local) | **5 bảng** metadata riêng biệt: `recommendation_datasets`, `recommendation_training_jobs`, `recommendation_models`, `recommendation_deployments`, `recommendation_worker_heartbeats`. | Khởi tạo độc lập bởi `MetadataDatabase` trong `ecom-recommendation`. |
| **Object Storage** | MinIO (S3-compatible) / `ARTIFACT_DIR` (Local) | Bucket `recommendation-artifacts` lưu dataset snapshots (JSON/Parquet) và model artifacts versioned. | Bucket & IAM policy tối thiểu (`recommendation-artifact-rw`) do `minio-init` tạo tự động. |

Tổng cộng lược đồ dữ liệu toàn hệ thống gồm **45 bảng, 309 thuộc tính, 57 khóa ngoại SQL** và **4 tham chiếu logic** sang phân hệ Recommendation:

![Lược đồ thực thể kết hợp tổng thể hệ thống NAOH (45 bảng)](docs/diagrams/database-unified/database-erd-unified.png)

*Do ERD tổng thể gồm 45 bảng có mật độ cao, nên mở bản vector hoặc PDF khổ lớn để phóng to chi tiết cột và khóa ngoại: [SVG vector](docs/diagrams/database-unified/database-erd-unified.svg) · [PDF khổ A2 ngang](docs/diagrams/database-unified/database-erd-unified.pdf) · [File draw.io](docs/diagrams/database-unified/database-erd-unified.drawio) · [Quy ước & kiểm chứng schema](docs/diagrams/database-unified/README.md).*

---

## 5. Kết quả đánh giá và benchmark thực nghiệm

Toàn bộ dữ liệu đo thô và báo cáo phân tích đối chứng được lưu trong [`docs/evaluations/`](docs/evaluations/README.md).

### 5.1 Tiến trình đánh giá Live AI Agent qua 3 mốc cải tiến (62 kịch bản, `prompt v2.0`, `concurrency=4`)

| Chỉ số | Mốc 1: Baseline (trước P0) | Mốc 2: Sau tối ưu P0 (`ecom-agent`) | Mốc 3: Sau Cache + Pool (`ecom-backend`) | Thay đổi tổng (Mốc 1 → Mốc 3) |
|---|---:|---:|---:|---:|
| **Pass Rate (62 kịch bản)** | `41.9%` (`26/62`) | `88.7%` (`55/62`) | **`90.3%` (`56/62`)** | **+48.4% (`+30` ca)** |
| **Hybrid Score trung bình (/100)** | `73.6` | `95.0` | **`95.5`** | **+21.9** |
| **Hard Grounding & Safety** | `46.8%` | `98.4%` | `95.2%` | **+48.4%** |
| **Tool & Filter `pass^1`** | `91.9%` | `90.3%` | **`95.2%`** | **+3.3%** |
| **Nhóm `hybrid_search`** | `0.0%` | `100.0%` | **`100.0%`** | **+100.0%** |
| **Nhóm `catalog_search`** | `0.0%` | `66.7%` | **`83.3%`** | **+83.3%** |
| **End-to-End `latency_p50_ms`** | `13,383.0 ms` | `11,921.5 ms` | **`11,860.0 ms`** | **-11.4% (`-1,523 ms`)** |
| **End-to-End `latency_p95_ms`** | `35,766.0 ms` | `29,859.0 ms` | **`26,469.0 ms`** | **-26.0% (`-9,297 ms`)** |
| **Tool `search_products` P50** | — | `1,594.5 ms` | **`140.5 ms`** | **-91.2% (`11.3×` nhanh hơn)** |
| **Tool `search_products` Max** | — | `15,328.0 ms` | **`5,375.0 ms`** | **-64.9% (cắt tail spike)** |
| **Tổng Input Tokens (62 ca)** | `663,948` | `566,263` | `595,107` | **-10.4% (`-68,841`)** |
| **HTTP / Tool Error Rate** | `0.0%` | `0.0%` | **`0.0%`** | Ổn định |

### 5.2 Benchmark đối chứng API Hybrid Search (Trước vs Sau Query Embedding Cache & Connection Pool)

Đo trực tiếp trên endpoint `GET /api/v1/products?search=...&search_mode=hybrid&page_size=5` ([báo cáo chi tiết](docs/evaluations/embedding-cache-connection-pool-report.md)):

| Kịch bản benchmark | Trước (không cache / không pool / timeout 30s) | Sau (TTL-LRU + Singleflight + Pool + fail-fast 5s) | Mức cải thiện |
|---|---:|---:|---:|
| **Warm repeat (15 lượt)** | Mean `8,955.2 ms` · P50 `1,299.5 ms` · P95 `30,194.2 ms` | Mean **`480.1 ms`** · P50 **`119.0 ms`** · P95 **`1,791.0 ms`** | **-94.6% mean (`18.7×`)**, **-90.8% P50** |
| **Đổi bộ lọc (5 lượt)** *(đổi `sort`, `min_price`, `max_price`, `page`)* | Mean `18,431.3 ms` · P50 `26,190.0 ms` · P95 `31,026.0 ms` | Mean **`123.2 ms`** · P50 **`122.7 ms`** · P95 **`136.9 ms`** | **-99.3% mean (`149.6×`)**, **-99.6% P95** |
| **Biến thể tiếng Việt (NFD / hoa-thường / khoảng trắng)** | Mean `2,302.7 ms` · P50 `1,731.8 ms` · P95 `4,998.7 ms` | Mean **`117.4 ms`** · P50 **`118.6 ms`** · P95 **`134.9 ms`** | **-94.9% mean (`19.6×`)**, **-97.3% P95** |
| **Burst 8 request đồng thời chưa cache (Singleflight)** | Wall `26,193.3 ms` · P95 `26,188.1 ms` | Wall **`5,154.7 ms`** · P95 **`5,138.4 ms`** *(8 req gom thành 1 call)* | **-80.3% wall-clock (`5.1×`)** |

### 5.3 Benchmark Information Retrieval cho Hybrid Search v2 (`BM25F + pgvector HNSW + Adaptive Weighted RRF`)

Đo trực tiếp 20 truy vấn 5 nhóm (Head Category, Specific Model, Tiếng Việt không dấu, Lỗi chính tả, Ngữ nghĩa tự nhiên) trên toàn bộ 1.298 sản phẩm công khai ([báo cáo chi tiết](docs/evaluations/hybrid-retrieval-bm25f-report.md)):

| Chế độ (`search_mode`) | NDCG@5 | MRR@5 | Recall@5 (capped) | Hit@5 | Zero-Result | Warm P50 | Tuân thủ `sort` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `keyword` *(SQL Token-AND `ILIKE` cũ)* | `0.1958` | `0.2500` | `0.1225` | `25.0%` | `60.0%` | `34.1 ms` | `4/4` (`100%`) |
| `bm25` *(BM25F tiếng Việt + bỏ dấu + fuzzy 3-gram)* | `0.8253` | `0.8933` | `0.7625` | `100.0%` | `0.0%` | **`25.7 ms`** | `4/4` (`100%`) |
| **`hybrid`** *(BM25F + HNSW + Adaptive RRF + Exact Hydration)* | **`0.9251`** | **`1.0000`** | **`0.9000`** | **`100.0%`** | **`0.0%`** | `41.7 ms` | **`4/4` (`100%`)** |

### 5.4 Đánh giá Admin Operations Copilot Thuần Đọc (`--suite admin`, 13 kịch bản, 12 công cụ Read-Only)

Mở rộng chế độ `admin` từ 4 lên **12 công cụ Read-Only ẩn PII** (phủ toàn sàn: KPI, System Health, AI Analytics & Turns, Kiểm duyệt sản phẩm & hồ sơ seller, Gian hàng, Đơn hàng, Nhật ký Audit và Tổng quan MLOps Recommendation; [báo cáo chi tiết](docs/evaluations/admin-copilot-readonly-report.md)):

| Chỉ số (`suite = admin`) | Kết quả thực tế | Ghi chú |
|---|---:|---|
| **Pass Rate & Release Gate** | **`100.0%` (`13/13`) · `PASS`** | Phủ `12/12` công cụ (`100%` offline & live), `Hybrid Score = 100.0/100` |
| **Tool Precision / Recall / F1 / Exact Match** | **`100.0%` / `100.0%` / `100.0%` / `100.0%`** | `0` lỗi tool, `0` vi phạm tool cấm, `Trace Coverage = 100%` |
| **Hard Grounding, Zero-PII & RBAC** | **`100.0%` (`13/13`)** | `0` lộ email/SĐT, `0` `pending_action`, Gateway chặn `customer → admin` (HTTP 403) |
| **Hiệu năng** | **P50 `9,735 ms` · P95 `15,109 ms`** | `cache_hit_rate = 49.8%` trên 13 ca đơn lượt |

---

## 6. Công nghệ sử dụng

| Lớp / Thành phần | Công nghệ khai báo trong repository |
|---|---|
| **Frontend** | React 19, TypeScript ~5.7, Vite 6, React Router 7, `lucide-react`, `react-markdown`, `remark-gfm`, Vitest 5, Node.js 22 trong CI/Compose. |
| **Commerce Backend** | Python 3.12 (yêu cầu `>=3.11`), FastAPI, Uvicorn, Pydantic 2, SQLAlchemy 2.x (sync), Alembic (14 revisions), PostgreSQL 15 + `pgvector` (HNSW), PyArrow, PyJWT, Argon2id (`argon2-cffi`), Google OAuth ID token, `httpx` connection pooling. |
| **Hybrid Search & Embedding** | BM25F tiếng Việt có trọng số trường (bỏ dấu `đ→d` + fuzzy 3-gram), `pgvector` HNSW cosine (`<=>`), Adaptive Weighted RRF ($k=60$), Exact `product_ids` hydration & bảo toàn `sort`, OpenAI-compatible Embedding API (`qwen/qwen3-embedding-8b`, 1536 chiều), TTL-LRU + NFC + Singleflight cache, background `embedding-worker`. |
| **AI Agent** | Python 3.12, FastAPI, OpenAI Responses API (`responses.stream`, retry backoff & fallback model), strict JSON Schema tool calling, SSE streaming, HITL action proposals, middleware pipeline, rolling summary, `httpx` async client, Hybrid 3-tier eval runner. |
| **Recommendation & MLOps** | Python 3.12, FastAPI, SQLAlchemy, PostgreSQL 15 (metadata), scikit-learn (TF-IDF / Cosine), PyArrow (Parquet staging), MinIO / S3-compatible object storage, `recommendation-worker` độc lập. |
| **Kiểm thử & CI/CD** | Ruff, Pytest, SQLite migration smoke check (`upgrade head` / `downgrade base`), `npm run typecheck`, Vitest, Vite build; GitHub Actions tại [`.github/workflows/ci.yml`](.github/workflows/ci.yml). |

Các phiên bản thư viện Python được khai báo theo khoảng trong từng `pyproject.toml`; xem các tệp manifest này để biết ràng buộc chi tiết.

---

## 7. Cấu trúc repository

```text
.
├── ecom-frontend/                     # React 19 SPA (storefront, seller center, admin panel, ChatWidget)
│   ├── src/app/                       # Router & role guards (Customer, Seller, Admin)
│   ├── src/components/chat/           # ChatWidget, ChatActionCard (HITL), ChatHistoryPanel, SSE UI
│   ├── src/features/                  # Feature modules (auth, cart, checkout, listing, reviews, seller, admin AI/MLOps)
│   ├── src/lib/api/                   # HTTP/SSE API clients (bao gồm chatService -> Backend Gateway)
│   └── src/pages/                     # Màn hình theo vai trò (public, auth, customer, seller, admin)
├── ecom-backend/                      # Commerce API, Hybrid Search, Assistant Gateway & Embedding Worker
│   ├── app/api/                       # Router gốc (/api/v1) và dependencies
│   ├── app/core/                      # Config (Pydantic Settings), JWT/Argon2id security
│   ├── app/modules/                   # 18 module nghiệp vụ (auth, users, sellers, catalog, inventory, carts,
│   │                                  # orders, payments, shipping, reviews, notifications, admin, assistant,
│   │                                  # recommendation, access, loyalty, promotions, returns)
│   ├── alembic/versions/              # 14 migrations (0001_initial -> 0014_pgvector_hybrid_search)
│   ├── init-db/                       # Script SQL seed demo (chạy tường minh, không tự chạy khi khởi động)
│   ├── scripts/                       # Tiện ích quản trị (VD: scripts.create_admin)
│   └── tests/                         # Unit & API contract tests
├── ecom-agent/                        # AI Assistant service (3 chế độ, HITL, middleware, eval)
│   ├── app/application/               # ChatService, TurnRunner, profiles, tools, actions (HITL), middlewares,
│   │                                  # streaming, summarizer, hydration, response_builder
│   ├── app/infrastructure/            # OpenAIResponsesGateway, Backend clients, sanitizer, telemetry, rate limiter
│   ├── app/eval/                      # Khung đánh giá Hybrid 3 tầng (graders, judge, calibration, reporting)
│   └── tests/                         # Unit/contract tests + customer_eval.json (40) + seller_eval.json (22)
├── ecom-recommendation/               # Recommendation API, batch trainer & MLOps worker
│   ├── app/application/               # Datasets, Parquet staging, training orchestration, ranking, evaluation
│   ├── app/infrastructure/            # Co-purchase, TF-IDF content similarity, MinIO/PostgreSQL stores, worker
│   ├── app/representation/api/v1/     # REST endpoints (datasets, training-jobs, models, deployments, recommendations)
│   └── tests/                         # Unit, integration & E2E tests
├── docs/
│   ├── diagrams/                      # Bộ sơ đồ kiến trúc tổng thể, Agent Service, Recommendation MLOps,
│   │                                  # Query Embedding Cache/Pool, ERD tổng thể 45 bảng và 7 sơ đồ tuần tự
│   └── evaluations/                   # Báo cáo đánh giá 3 mốc (62 ca live) & dữ liệu benchmark Hybrid Search
├── infra/minio/                       # File license mount read-only vào MinIO container
├── .github/workflows/ci.yml           # CI 4 job độc lập (backend, agent, recommendation, frontend)
├── docker-compose.yml                 # Cấu hình chạy trọn bộ 10 service local
├── DEMO.md                            # Kịch bản trình diễn 20–25 phút và tài khoản demo
└── README.md                          # Tài liệu mô tả tổng quan và hướng dẫn vận hành
```

---

## 8. Yêu cầu và cấu hình môi trường

### Yêu cầu môi trường

- **Chạy bằng Docker Compose:**
  - Docker Engine/Desktop và Docker Compose plugin.
  - Kết nối mạng để kéo image container và chạy `npm ci` trong container `frontend`.
  - Tệp license MinIO tại `infra/minio/minio.license` (được mount read-only vào container `minio`).
  - Các biến bắt buộc trong root `.env` (`DATABASE_URL`, `JWT_SECRET`, `RECOMMENDATION_API_KEY`, `AGENT_API_KEY`, cấu hình PostgreSQL/Recommendation PostgreSQL, MinIO credentials, tùy chọn `EMBEDDING_API_*` và `GOOGLE_CLIENT_ID`) cùng `ecom-agent/.env.agent` và `ecom-recommendation/.env.recommendation`.
- **Chạy local không dùng Docker:**
  - Node.js 22+ và npm cho `ecom-frontend`.
  - Python 3.12+ (dự án khai báo `>=3.11`) và virtualenv/`uv`.
  - PostgreSQL 15 (có extension `pgvector` nếu bật Hybrid Search) và MinIO (nếu chạy chế độ `STORAGE_BACKEND=minio`).
  - Endpoint LLM tương thích OpenAI Responses API cho `ecom-agent` (và endpoint Embedding API nếu bật Hybrid Search).

### Cấu hình biến môi trường

Chỉ tạo tệp local từ tệp mẫu khi tệp đích chưa tồn tại; không ghi đè credentials đang dùng và **không commit tệp `.env` thật**.

| File mẫu | File local thường dùng | Mục đích |
|---|---|---|
| `.env.example` | `.env` | Cấu hình Docker Compose: PostgreSQL, `DATABASE_URL`, `JWT_SECRET`, cổng dịch vụ, `RECOMMENDATION_API_KEY`, `AGENT_API_KEY`, MinIO, Recommendation PostgreSQL, `EMBEDDING_API_*`, `GOOGLE_CLIENT_ID`. |
| `ecom-backend/.env.backend.example` | `ecom-backend/.env.backend` | Chạy backend local: `DATABASE_URL`, `JWT_SECRET`, CORS, Recommendation URL/key, Agent URL/key, Embedding/Cache/Pool settings, Google Client ID. |
| `ecom-frontend/.env.example` | `ecom-frontend/.env` (tùy chọn) | `VITE_API_BASE_URL`, `VITE_GOOGLE_CLIENT_ID`, `AGENT_PROXY_TARGET`. |
| `ecom-recommendation/.env.example` | `ecom-recommendation/.env.recommendation` | `API_KEY` (≥32 ký tự), chế độ lưu trữ/worker và cấu hình Recommendation (Compose override một số biến từ root `.env`). |
| `ecom-agent/.env.agent.example` | `ecom-agent/.env.agent` | Cấu hình LLM (`OPENAI_API_BASE`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_FALLBACK_MODEL`), URL backend và key tích hợp. |

> Khi provider LLM chạy trên máy host còn `agent` chạy trong Docker, sử dụng `http://host.docker.internal:<port>/v1` thay cho `localhost`.

---

## 9. Khởi chạy hệ thống

### 9.1 Khởi chạy bằng Docker Compose

1. Tạo root `.env` từ `.env.example` cùng `ecom-agent/.env.agent` và `ecom-recommendation/.env.recommendation` từ các tệp mẫu tương ứng; thay toàn bộ giá trị placeholder bằng secret mạnh.
2. Xác nhận `infra/minio/minio.license` tồn tại và hợp lệ.
3. Khởi chạy toàn bộ stack:

   ```bash
   docker compose up -d --build --wait
   ```

   Compose khởi chạy theo thứ tự healthcheck: PostgreSQL (`pgvector`), Recommendation PostgreSQL, MinIO & `minio-init`, Recommendation API & worker, Backend (tự chạy `alembic upgrade head`), `embedding-worker`, Agent và Frontend.
4. Truy cập các địa chỉ dịch vụ:
   - **Frontend SPA:** `http://localhost:5173`
   - **Commerce Backend OpenAPI:** `http://localhost:8000/docs` (`/health`, `/ready`)
   - **Recommendation OpenAPI:** `http://localhost:8001/docs` (`/api/v1/health/live`, `/api/v1/health/ready`)
   - **AI Agent OpenAPI:** `http://localhost:8002/docs` (`/health`)
   - **MinIO Console:** `http://localhost:9001`
5. Kiểm tra trạng thái và log:

   ```bash
   docker compose ps
   docker compose logs --tail=100 backend embedding-worker agent recommendation recommendation-worker frontend
   ```

#### Lưu ý về migration và dữ liệu volume

Alembic là nguồn duy nhất quản lý schema của Commerce DB (`0001`–`0014`). Trước khi chạy trên CSDL cũ không có lịch sử Alembic, cần sao lưu và tham khảo [`ecom-backend/migrations/README.md`](ecom-backend/migrations/README.md). Không chạy `docker compose down -v`, không tự ý `alembic stamp` và lưu ý rằng sửa `.env` không tự đổi mật khẩu trong volume PostgreSQL đã tồn tại. SQL demo trong `ecom-backend/init-db/` không tự động chạy lúc khởi động.

### 9.2 Chạy local không dùng Docker

Chạy trong từng thư mục dịch vụ sau khi đã cấu hình CSDL và tệp `.env` tương ứng:

- **Backend & Embedding Worker (`ecom-backend/`):**
  ```bash
  python -m venv .venv
  # Kích hoạt virtualenv
  python -m pip install -e ".[dev]"
  python -m alembic upgrade head
  uvicorn app.main:app --reload --port 8000
  # Terminal khác (nếu bật Hybrid Search):
  python -m app.modules.catalog.embedding_worker --interval 1
  ```
- **Frontend (`ecom-frontend/`):**
  ```bash
  npm ci
  npm run dev
  ```
- **Recommendation API & Worker (`ecom-recommendation/`):**
  ```bash
  python -m venv .venv
  # Kích hoạt virtualenv
  python -m pip install -e ".[dev]"
  uvicorn app.main:app --reload --port 8001
  # Terminal khác (khi đặt TRAINING_EXECUTION=worker và dùng chung DB/storage):
  python -m app.infrastructure.worker
  ```
- **AI Agent (`ecom-agent/`):**
  ```bash
  python -m venv .venv
  # Kích hoạt virtualenv
  python -m pip install -e ".[dev]"
  uvicorn app.main:app --reload --port 8002
  ```

---

## 10. Tài khoản và luồng demo

### Tạo tài khoản quản trị đầu tiên

Repository không commit sẵn tài khoản hay mật khẩu admin mặc định. Khởi tạo admin tương tác bằng lệnh:

```bash
docker compose exec backend python -m scripts.create_admin
```

*(Hoặc `python -m scripts.create_admin` khi chạy local trong `ecom-backend/`).* Script kiểm tra mật khẩu tối thiểu 12 ký tự và từ chối email đã tồn tại.

### Tóm tắt 3 luồng trình diễn chính

Xem kịch bản chi tiết 20–25 phút và hướng dẫn nạp bộ dữ liệu demo trong [`DEMO.md`](DEMO.md):

1. **Luồng Commerce đa nhà bán:** Admin tạo danh mục/thương hiệu & duyệt hồ sơ seller → Seller tạo sản phẩm/SKU và gửi duyệt → Admin duyệt (`approved`, `embedding-worker` tự lập chỉ mục vector) → Customer tìm kiếm (Hybrid Search), thêm giỏ, nhận báo giá và đặt COD → Seller xử lý `PENDING → CONFIRMED → PROCESSING → SHIPPED` → Customer xác nhận nhận hàng (`DELIVERED`) & đánh giá → Seller phản hồi đánh giá và nhắn tin.
2. **Luồng AI Assistant & HITL:** Người dùng mở `ChatWidget` theo vai trò (`customer` / `seller` / `admin`), hỏi bằng tiếng Việt tự nhiên (tìm sản phẩm ngữ nghĩa, so sánh, kiểm tra đơn/tồn kho, KPI sàn), nhận câu trả lời streaming SSE có căn cứ, kiểm tra thẻ xác nhận `ChatActionCard` trước khi thực thi thao tác ghi HITL, gửi feedback `up`/`down` và theo dõi chỉ số trên `/admin/ai-analytics`.
3. **Luồng Recommendation MLOps:** Admin mở `/admin/recommendation` → tạo dataset extraction từ đơn hàng `DELIVERED` → gửi training job cho `recommendation-worker` → xem chỉ số đánh giá offline theo thời gian → **kích hoạt tường minh** phiên bản mô hình (hoặc rollback phiên bản trước) → kiểm tra gợi ý cá nhân hóa trên storefront và đối chiếu fallback phổ biến với tài khoản chưa có lịch sử mua.

---

## 11. Kiểm thử và CI

Chạy kiểm tra theo từng phân hệ:

| Service | Lint / Kiểm tra tĩnh | Test / Build / Eval |
|---|---|---|
| **Backend** | `ruff check --select E9,F63,F7,F82 app tests` | `pytest -q`; smoke check migration: `python -m alembic upgrade head && python -m alembic downgrade base` |
| **Agent** | `ruff check --select E9,F63,F7,F82 app tests` | `pytest -q`; offline eval audit: `python -m app.eval.runner --mode offline --suite all` |
| **Recommendation** | `ruff check app tests` | `pytest -q` |
| **Frontend** | `npm run typecheck` | `npm test`; `npm run build` |

Workflow GitHub Actions tại [`.github/workflows/ci.yml`](.github/workflows/ci.yml) chạy 4 job song lập (`backend`, `agent`, `recommendation`, `frontend`) trên Python 3.12 và Node.js 22.

---

## 12. Giới hạn hiện tại và backlog

Phiên bản hiện tại phục vụ trình diễn và nghiên cứu khóa luận, chưa phải sàn thương mại điện tử production đầy đủ. Các hạng mục chưa hoàn thiện gồm:

- **Thanh toán, vận chuyển & tài chính:** Hiện chỉ hỗ trợ checkout COD (`FREE_SHIPPING`), chưa tích hợp cổng thanh toán trực tuyến (MoMo/VNPay/ngân hàng), đối soát COD, tính phí vận chuyển theo hãng, thuế, hóa đơn, voucher/flash sale hay điểm thưởng loyalty phía backend.
- **Xác thực & quản trị nâng cao:** Đã có đăng nhập mật khẩu và Google OAuth, nhưng chưa có OTP điện thoại, gửi email xác minh thực, quên/đặt lại mật khẩu, 2FA, đăng nhập rate-limit riêng hay phân quyền động chi tiết cho nhân viên shop, KYC và quy trình khiếu nại/đổi trả hoàn tiền phía backend.
- **Giao tiếp thời gian thực & media:** Tin nhắn shop–khách đang dùng REST (chưa có WebSocket push), thông báo mới ở dạng in-app (chưa gửi email/push ngoài), chưa có API upload ảnh sản phẩm/đánh giá lên S3/MinIO và chưa có đồng bộ giỏ hàng cho guest.
- **AI Assistant & tìm kiếm:**
  - Trợ lý AI chỉ hỗ trợ người dùng đã đăng nhập (`customer`, `seller`, `admin`); HITL hiện hỗ trợ 8 hành động có xác nhận cho `customer`/`seller` (chưa có checkout tự động hay thao tác ghi cho `admin`).
  - Chính sách sàn lưu tĩnh trong `ecom-agent/app/domain/policies.py` thay vì RAG/CMS động.
  - `QueryEmbeddingCache`, `UserRateLimiter` và `InMemoryConversationLockManager` đang lưu trong bộ nhớ tiến trình — cần chuyển sang **Redis** khi triển khai nhiều replica.
  - `EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS` mặc định `5.0s` có thể cân nhắc nâng lên ~`8.0s` để giảm tỷ lệ fallback khi cold miss trên upstream OpenRouter.
- **MLOps & vận hành production:** Đánh giá offline hiện mang tính cung cấp thông tin cho quản trị viên, chưa cưỡng chế **quality gate tự động** khi kích hoạt mô hình; chưa có hệ thống giám sát drift/observability production, kiểm thử tải hoặc hardening hạ tầng triển khai công khai.

---

## 13. Tài liệu chi tiết & Tài liệu tham khảo

### Tài liệu nội bộ trong repository

- **Backend Commerce:** [`ecom-backend/README.md`](ecom-backend/README.md) · [`ecom-backend/migrations/README.md`](ecom-backend/migrations/README.md)
- **AI Assistant (`ecom-agent`):** [`ecom-agent/README.md`](ecom-agent/README.md)
- **Recommendation & MLOps (`ecom-recommendation`):** [`ecom-recommendation/README.md`](ecom-recommendation/README.md)
- **Kịch bản Demo:** [`DEMO.md`](DEMO.md)
- **Báo cáo đánh giá & Benchmark:** [`docs/evaluations/README.md`](docs/evaluations/README.md) · [`docs/evaluations/hybrid-retrieval-bm25f-report.md`](docs/evaluations/hybrid-retrieval-bm25f-report.md) · [`docs/evaluations/admin-copilot-readonly-report.md`](docs/evaluations/admin-copilot-readonly-report.md) · [`docs/evaluations/embedding-cache-connection-pool-report.md`](docs/evaluations/embedding-cache-connection-pool-report.md) · [`docs/evaluations/long-memory-compaction-report.md`](docs/evaluations/long-memory-compaction-report.md)
- **Sơ đồ hệ thống & CSDL:** [`system-architecture`](docs/diagrams/system-architecture/README.md) · [`agent-service`](docs/diagrams/agent-service/README.md) · [`recommendation-flow`](docs/diagrams/recommendation-flow/README.md) · [`embedding-cache-pool`](docs/diagrams/embedding-cache-pool/query-embedding-cache-pool.svg) · [`database-unified`](docs/diagrams/database-unified/README.md) · [`sequence-merged`](docs/diagrams/sequence-merged/README.md)

### Tài liệu tham khảo

#### Kiến trúc Agent, Prompt Caching & Evaluation
- OpenAI — Prompt Caching (tối ưu tiền tố tĩnh và giảm chi phí/độ trễ token): [Prompt Caching Guide](https://platform.openai.com/docs/guides/prompt-caching)
- OpenAI — Structured Outputs (ép schema JSON nghiêm ngặt cho phản hồi và tool calling): [Structured Outputs Guide](https://platform.openai.com/docs/guides/structured-outputs)
- Anthropic Engineering — Thiết kế kiến trúc Agent & tối ưu công cụ (Agent-Computer Interface): [Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents)
- Anthropic Engineering — Khung đánh giá Agent đa tầng (`pass@k` / `pass^k`, hybrid graders, transcript review): [Demystifying Evals for AI Agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Wu et al. (ICLR 2025) — *LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory* ([arXiv:2410.10813](https://arxiv.org/abs/2410.10813))
- Laban et al. (Microsoft Research, 2025) — *LLMs Get Lost In Multi-Turn Conversation* ([arXiv:2505.06120](https://arxiv.org/abs/2505.06120))
- Deshpande et al. (2025) — *MultiChallenge: A Realistic Multi-Turn Conversation Evaluation Benchmark* ([arXiv:2501.17399](https://arxiv.org/abs/2501.17399))
- Hugging Face Cookbook — LLM-as-a-Judge: [LLM Judge Guide](https://huggingface.co/learn/cookbook/en/llm_judge)
- DeepEval — Phương pháp đánh giá LLM-as-a-Judge: [LLM-as-a-Judge Blog](https://deepeval.com/blog/llm-as-a-judge)

#### Bảo mật AI Agent, Đặc quyền Tối thiểu & Bảo vệ PII
- OWASP Foundation (2025) — *OWASP Top 10 for Large Language Model Applications v2.0* ([genai.owasp.org](https://genai.owasp.org/llm-top-10/) — cơ sở phòng chống **LLM02: Sensitive Information Disclosure** và **LLM06: Excessive Agency** cho Admin Read-Only Copilot).
- Saltzer & Schroeder (Proceedings of the IEEE, 1975) — *The Protection of Information in Computer Systems* (nguyên tắc **Least Privilege / Đặc quyền tối thiểu** trong thiết kế phân quyền hệ thống).
- NIST (2023) — *Artificial Intelligence Risk Management Framework (AI RMF 1.0, NIST AI 100-1)* ([nist.gov/itl/ai-risk-management-framework](https://www.nist.gov/itl/ai-risk-management-framework) — khung quản trị rủi ro, truy vết và kiểm soát truy cập theo vai trò cho hệ thống AI).

#### Hybrid Search, Query Embedding Caching & Concurrency
- Robertson & Zaragoza (2009) — *The Probabilistic Relevance Framework: BM25 and Beyond* (Foundations and Trends in Information Retrieval — nền tảng thuật toán xếp hạng từ vựng Okapi BM25 và BM25F có trọng số trường).
- Malkov & Yashunin (IEEE TPAMI 2018) — *Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs* ([arXiv:1603.09320](https://arxiv.org/abs/1603.09320) — nền tảng chỉ mục đồ thị HNSW trong `pgvector`).
- Kusupati et al. (NeurIPS 2022) — *Matryoshka Representation Learning* ([arXiv:2205.13147](https://arxiv.org/abs/2205.13147) — kỹ thuật cắt chiều embedding linh hoạt `dimensions=1536` trên mô hình embedding hiện đại).
- Bruch, Gai & Ingber (ACM TOIS 2023) — *An Analysis of Fusion Functions for Hybrid Retrieval* ([arXiv:2210.11934](https://arxiv.org/abs/2210.11934) — phân tích hàm hợp nhất có trọng số giữa tìm kiếm từ vựng BM25 và tìm kiếm vector dense).
- Baeza-Yates, Gionis, Junqueira, Murdock, Plachouras & Silvestri (SIGIR 2007) — *The Impact of Caching on Search Engines* (phân phối Zipf của truy vấn và hiệu quả caching tầng trung gian trong công cụ tìm kiếm).
- Cormack, Clarke & Büttcher (SIGIR 2009) — *Reciprocal Rank Fusion outperforms Condorcet and Individual Rank Learning Methods* (nền tảng thuật toán RRF với $k=60$ trong tìm kiếm lai).
- Fu Bang (ACL NLP-OSS 2023) — *GPTCache: An Open-Source Semantic Cache for LLM Applications Enabling Faster Answers and Cost Savings* ([ACL Anthology](https://aclanthology.org/2023.nlposs-1.24/)).
- Waris Gill, Ali Anwar & Muhammad Ali Gulzar (2024, IEEE IPDPS) — *MeanCache: User-Centric Semantic Cache for Large Language Model Based Web Services* ([arXiv:2403.02694](https://arxiv.org/abs/2403.02694)).
- Jin et al. (2024) — *RAGCache: Efficient Knowledge Caching for Retrieval-Augmented Generation* ([arXiv:2404.12457](https://arxiv.org/abs/2404.12457)).
- Proximity (2025) — *Leveraging Approximate Caching for Faster Retrieval-Augmented Generation* ([arXiv:2503.05530](https://arxiv.org/abs/2503.05530)).
- Vattani, Chierichetti & Lowenstein (VLDB 2015) — *Optimal Probabilistic Cache Stampede Prevention* (thuật toán XFetch & bài toán Cache Stampede / Thundering Herd).
- Latency Percentiles & Tail Latency Analysis: [sreference.com/latency-percentiles](https://sreference.com/latency-percentiles/) · [arXiv:2411.15594](https://arxiv.org/pdf/2411.15594)

#### HTTP Connection Pooling & Vòng đời Dịch vụ
- HTTPX Official Documentation — Tái sử dụng kết nối TCP/TLS và cấu hình `httpx.Limits`: [Clients](https://www.python-httpx.org/advanced/clients/), [Resource Limits](https://www.python-httpx.org/advanced/resource-limits/)
- FastAPI Official Documentation — Quản lý tài nguyên dùng chung theo vòng đời ứng dụng: [Lifespan Events](https://fastapi.tiangolo.com/advanced/events/)
