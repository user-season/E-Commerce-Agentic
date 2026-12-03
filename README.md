# NAOH — Nền tảng thương mại điện tử đa nhà bán

NAOH là hệ thống marketplace đa nhà bán, gồm giao diện React, backend thương mại FastAPI, dịch vụ gợi ý sản phẩm có pipeline MLOps, và dịch vụ trợ lý mua sắm dùng LLM tool-calling. Dự án được phát triển trong bối cảnh khóa luận tốt nghiệp IUH. Tài liệu này mô tả phạm vi theo mã nguồn và cấu hình hiện tại; các tính năng được liệt kê ở tài liệu ý tưởng không mặc nhiên đồng nghĩa đã được triển khai hoặc đang được bật.

## Mục lục

- [Phạm vi hiện tại](#phạm-vi-hiện-tại)
- [Công nghệ](#công-nghệ)
- [Kiến trúc](#kiến-trúc)
- [Cấu trúc repository](#cấu-trúc-repository)
- [Yêu cầu môi trường](#yêu-cầu-môi-trường)
- [Cấu hình môi trường](#cấu-hình-môi-trường)
- [Khởi chạy bằng Docker Compose](#khởi-chạy-bằng-docker-compose)
- [Chạy local không dùng Docker](#chạy-local-không-dùng-docker)
- [Tài khoản và luồng demo](#tài-khoản-và-luồng-demo)
- [Kiểm thử và CI](#kiểm-thử-và-ci)
- [Giới hạn và backlog](#giới-hạn-và-backlog)
- [Tài liệu tham khảo](#tài-liệu-tham-khảo)

## Phạm vi hiện tại

Backend có các module cho guest, customer, seller và admin. Các API commerce chính được mount dưới `/api/v1` theo `ecom-backend/app/api/router.py`; frontend có các màn hình theo vai trò. Bảng sau tóm tắt hành vi API được ghi nhận trong backend README và router hiện tại, không phải cam kết về mọi màn hình UI.

| Vai trò | Hành vi đã có trong backend |
|---|---|
| Guest | Xem danh mục, sản phẩm (tìm kiếm, lọc giá/brand/rating/thuộc tính/tồn kho, sắp xếp), cửa hàng (`/shops`, `/shops/search`), gợi ý theo sản phẩm; đăng ký và đăng nhập. |
| Customer | Đổi mật khẩu, làm mới/thu hồi phiên (`refresh` cookie & `logout`); quản lý địa chỉ, wishlist, cửa hàng theo dõi; giỏ hàng; báo giá & checkout COD (từ giỏ hoặc mua trực tiếp, hỗ trợ `quote_token`/`idempotency_key`); xem/hủy đơn theo điều kiện, xác nhận đã nhận; đánh giá sản phẩm đã giao; nhắn tin với shop (REST) và thông báo in-app; nhận gợi ý cá nhân hóa (fallback phổ biến khi thiếu dữ liệu/dịch vụ). |
| Seller | Nộp hồ sơ đăng ký; quản lý cửa hàng (gồm chế độ nghỉ bán, mời thành viên); quản lý sản phẩm/SKU/ảnh, tồn kho và cảnh báo tồn thấp (`low-stock`); xem KPI/analytics gian hàng; xem, xử lý và hủy đơn thuộc shop; trả lời đánh giá và nhắn tin với khách hàng. |
| Admin | Duyệt hồ sơ seller/sản phẩm; quản lý danh mục, thương hiệu, trạng thái user/shop; xem chi tiết user/shop/sản phẩm/hồ sơ/đơn hàng; dashboard toàn sàn, thống kê AI Assistant (`/admin/ai/overview`, `/admin/ai/turns`) và audit log có lọc/xuất CSV; trích xuất/xóa dataset, gửi training job, xem/xóa model và kích hoạt/rollback phiên bản gợi ý. |

**AI Assistant:** `ecom-agent` là service FastAPI độc lập hỗ trợ ba chế độ theo vai trò: **`customer`** (15 read-only tools + 4 HITL proposal tools), **`seller`** (13 read-only tools + 4 HITL proposal tools) và **`admin`** (4 read-only operational tools). Agent sử dụng OpenAI Responses API với strict JSON Schema tool calling, middleware pipeline (compaction, page context, guardrails/off-topic scope guard), dynamic intent routing, rolling conversation summary, phản hồi có cấu trúc và streaming SSE (`/api/v1/chat/messages/stream`). Các thao tác ghi (như thêm vào giỏ, yêu thích, theo dõi shop, hủy/chuyển trạng thái đơn, trả lời đánh giá/tin nhắn, điều chỉnh tồn kho) chỉ được đề xuất dưới dạng `pending_action` theo mô hình **Human-in-the-Loop (HITL)** và chỉ thực thi qua `POST /api/v1/chat/actions/execute` sau khi người dùng xác nhận rõ ràng. Lịch sử hội thoại, feedback (`POST /api/v1/chat/feedback`) và telemetry được lưu tập trung trong PostgreSQL qua `ecom-backend` (`/api/v1/assistant/...`); agent đi kèm khung đánh giá Hybrid 3 tầng (`app.eval.runner`). Service `agent` hiện đã được bật mặc định trong `docker-compose.yml`. Xem chi tiết tại [ecom-agent/README.md](ecom-agent/README.md).

## Công nghệ

| Lớp | Công nghệ khai báo trong repository |
|---|---|
| Frontend | React 19, TypeScript, Vite 6, React Router 7, Vitest 5, Node.js 22 trong CI/Compose. |
| Commerce backend | Python 3.12 trong CI/container, FastAPI, Pydantic 2, SQLAlchemy 2.x (sync), Alembic (11 revisions), PostgreSQL, JWT + httpOnly refresh cookie, Argon2id. |
| Recommendation | Python 3.12 trong container, FastAPI, SQLAlchemy, PostgreSQL, scikit-learn, PyArrow (Parquet staging), MinIO/S3-compatible object storage, worker riêng. |
| Agent | Python 3.12 trong CI/container, FastAPI, OpenAI Responses API (`responses.stream`, retry/fallback model), strict JSON Schema tool calling, SSE streaming, HITL action proposals, middleware pipeline, rolling summary, `httpx` async client, Hybrid 3-tier eval runner. |
| Kiểm tra chất lượng | Ruff, Pytest, npm typecheck/test/build; GitHub Actions workflow tại `.github/workflows/ci.yml`. |

Các phiên bản thư viện Python được khai báo theo khoảng trong từng `pyproject.toml`; xem các manifest này để biết constraint chính xác.

## Kiến trúc

```mermaid
flowchart LR
    Browser[Trình duyệt]
    FE[ecom-frontend :5173]
    BE[ecom-backend :8000\n/api/v1, /docs, /health, /ready]
    REC[ecom-recommendation :8001\n/docs, /api/v1/health/live]
    WORKER[recommendation-worker]
    AG[ecom-agent :8002\n/docs, /health]
    PG[(postgres :5432\ncommerce DB)]
    RPG[(recommendation-postgres\nhost :5433 mặc định\ncontainer :5432)]
    MINIO[MinIO :9000 API\n:9001 Console]

    Browser --> FE
    FE --> BE
    FE --> AG
    AG --> BE
    BE --> PG
    BE --> REC
    REC --> RPG
    WORKER --> RPG
    REC --> MINIO
    WORKER --> MINIO
```

Compose khai báo các service `postgres`, `recommendation-postgres`, `minio`, `minio-init`, `recommendation`, `recommendation-worker`, `frontend`, `backend`, `embedding-worker` và `agent`. Recommendation dùng PostgreSQL cho metadata/job/model registry và MinIO cho dataset/artifact trong cấu hình Compose. Backend gọi Recommendation và kiểm tra sức khỏe Agent; agent truy cập backend qua API; frontend phụ thuộc healthcheck của `agent` và proxy đường dẫn `/agent` sang container `agent`. Compose có healthcheck cho database, backend, frontend, MinIO, Recommendation và Agent, đồng thời dùng health-gated dependencies cho một số service. Frontend chạy `npm ci` khi khởi động nên cần kết nối npm registry.

| Service | Cổng host mặc định | Endpoint / ghi chú |
|---|---:|---|
| Frontend | 5173 | Vite dev server. |
| Backend | 8000 (`API_PORT`) | `/docs`, `/health`, `/ready`; `/ready` kiểm tra kết nối database. |
| Embedding worker | — | Worker nền tạo embedding sản phẩm (`app.modules.catalog.embedding_worker`), không publish HTTP port. |
| Recommendation API | 8001 | `/docs`, `/api/v1/health/live`, `/api/v1/health/ready`. Liveness không bảo đảm có model active. |
| Recommendation worker | — | Worker nền, không publish HTTP port. |
| Agent | 8002 | `/docs`, `/health`; bật mặc định trong Compose (cần `ecom-agent/.env.agent`). |
| PostgreSQL commerce | 5432 (`POSTGRES_PORT`) | Database nghiệp vụ. |
| PostgreSQL recommendation | 5433 mặc định trong Compose (`RECOMMENDATION_POSTGRES_PORT`) | Host port cấu hình được; trong container lắng nghe 5432. `.env.example` mẫu hiện đặt 5434, hãy dùng giá trị thực trong `.env`. |
| MinIO | 9000 API, 9001 Console | Cổng host có thể đổi qua `MINIO_API_PORT`, `MINIO_CONSOLE_PORT`. |

> Một số cổng được ánh xạ trên `127.0.0.1` để chỉ truy cập từ máy host. Hãy kiểm tra `docker-compose.yml` và `.env` của môi trường bạn dùng khi cần địa chỉ chính xác.

## Cấu trúc repository

```text
.
├── ecom-frontend/          # SPA React, feature, trang, API client và test
├── ecom-backend/           # Commerce API, module nghiệp vụ, Alembic, scripts, tests
├── ecom-recommendation/    # Recommendation API, training/evaluation, worker, tests
├── ecom-agent/             # Chat assistant API, tool calling, eval và tests
├── infra/minio/            # License được mount vào MinIO
├── .github/workflows/      # CI GitHub Actions
├── docker-compose.yml      # Các service phát triển local
└── README.md               # Hướng dẫn tổng quan
```

Trong backend, mã nguồn chính nằm ở `app/modules/` theo miền nghiệp vụ; migration ở `alembic/`; lệnh quản trị ở `scripts/`; test ở `tests/`. Recommendation đặt API/use case/adapters trong `app/`, worker tại `app/infrastructure/worker.py`. Frontend tổ chức theo `src/features/`, `src/pages/`, `src/app/` và `tests/`.

## Yêu cầu môi trường

### Chạy bằng Docker Compose

- Docker Engine/Desktop và Docker Compose plugin.
- Mạng cho phép tải image container và chạy `npm ci` (frontend cài dependencies lúc container khởi động).
- File license MinIO tại `infra/minio/minio.license`, do Compose mount read-only vào container MinIO.
- Các giá trị bắt buộc trong root `.env`, đặc biệt `DATABASE_URL`, `JWT_SECRET`, `RECOMMENDATION_API_KEY`, `AGENT_API_KEY`, PostgreSQL/Recommendation PostgreSQL và MinIO credentials.

### Chạy local không dùng Docker

- Node.js 22+ và npm cho frontend.
- Python 3.12+ được khuyến nghị (project khai báo Python `>=3.11`) hoặc `uv`/virtualenv.
- PostgreSQL và MinIO nếu cần chạy các tính năng phụ thuộc; cấu hình URL/credentials trong môi trường từng service.
- Agent cần một LLM provider tương thích OpenAI và API key hợp lệ.

## Cấu hình môi trường

Chỉ tạo file local từ mẫu nếu file đích chưa tồn tại; không ghi đè cấu hình/credentials đang dùng. Không commit file `.env` thật hoặc chia sẻ secret.

| File mẫu | File local thường dùng | Mục đích |
|---|---|---|
| `.env.example` | `.env` | Compose interpolation: PostgreSQL, `DATABASE_URL`, `JWT_SECRET`, ports, `RECOMMENDATION_API_KEY`, `AGENT_API_KEY`, MinIO và Recommendation PostgreSQL. |
| `ecom-backend/.env.backend.example` | `ecom-backend/.env.backend` | Backend local: `DATABASE_URL`, `JWT_SECRET`, CORS, Recommendation URL/API key, Agent API key. |
| `ecom-frontend/.env.example` | `ecom-frontend/.env` (nếu cần) | `VITE_API_BASE_URL` tùy chọn; `AGENT_PROXY_TARGET` dùng cho proxy dev nếu agent chạy riêng. |
| `ecom-recommendation/.env.example` | `ecom-recommendation/.env.recommendation` | `API_KEY`, storage/database và Recommendation settings. Compose override một số cấu hình qua root `.env`. |
| `ecom-agent/.env.agent.example` | `ecom-agent/.env.agent` | OpenAI-compatible provider: `OPENAI_API_BASE`, `OPENAI_API_KEY`, `OPENAI_MODEL`, backend URL và agent key. |

Khi LLM provider chạy trên máy host nhưng agent chạy trong Docker, dùng `host.docker.internal` thay vì `localhost` trong URL provider. Compose bật service `agent` mặc định (đọc `ecom-agent/.env.agent` và nhận `BACKEND_API_URL`, `JWT_SECRET`, `AGENT_API_KEY` từ root `.env`), nên cần tạo `ecom-agent/.env.agent` trước khi chạy `docker compose up`. Nếu chỉ chạy agent local, đặt `BACKEND_API_URL` trỏ đến backend đang chạy.

## Khởi chạy bằng Docker Compose

1. Tạo root `.env` từ `.env.example` và các file service cần thiết theo bảng trên; thay mọi giá trị placeholder bằng secret riêng, mạnh. Không đổi credentials của database đang có volume trừ khi thực hiện quy trình xoay credential có chủ đích.
2. Xác nhận file `infra/minio/minio.license` tồn tại và hợp lệ cho môi trường của bạn.
3. Khởi chạy:

   ```bash
   docker compose up -d --build --wait
   ```

   Compose khởi động PostgreSQL, MinIO, Recommendation API/worker, backend, `embedding-worker`, `agent` và frontend theo dependency/healthcheck. Backend chạy `python -m alembic upgrade head` trước khi start.
4. Mở frontend tại `http://localhost:5173`; API docs backend `http://localhost:8000/docs`, Recommendation `http://localhost:8001/docs`, Agent `http://localhost:8002/docs`.
5. Kiểm tra trạng thái và log:

   ```bash
   docker compose ps
   docker compose logs --tail=100 backend embedding-worker agent recommendation recommendation-worker frontend
   ```

   Nếu cần kiểm tra MinIO/PostgreSQL, xem log theo tên service tương ứng.

### Lưu ý migration

Alembic là nguồn quản lý schema. Trong Compose hiện tại, backend tự chạy `alembic upgrade head` trước khi start. Trước khi dùng với database cũ, sao lưu và đọc [hướng dẫn migration](ecom-backend/migrations/README.md). Không tự ý `alembic stamp`, không xóa volume hoặc tạo lại database để né lỗi migration. Đổi giá trị `.env` không tự đổi mật khẩu bên trong volume PostgreSQL hiện có. SQL demo không tự chạy khi khởi động.

## Chạy local không dùng Docker

Các lệnh dưới đây chạy từ thư mục service tương ứng; database/API phụ thuộc phải được cấu hình và khởi động riêng.

### Backend

```bash
cd ecom-backend
python -m venv .venv
# Kích hoạt virtualenv theo shell của bạn
python -m pip install -e ".[dev]"
# Đặt DATABASE_URL, JWT_SECRET và biến cần thiết; Alembic:
python -m alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Backend settings đọc `ecom-backend/.env.backend` nếu file này tồn tại.

### Frontend

```bash
cd ecom-frontend
npm ci
npm run dev
```

Frontend dùng API backend tại `VITE_API_BASE_URL` (xem `.env.example` và Vite config).

### Recommendation API và worker

```bash
cd ecom-recommendation
python -m venv .venv
# Kích hoạt virtualenv theo shell của bạn
python -m pip install -e ".[dev]"
# Cấu hình .env.recommendation (ít nhất API_KEY); chế độ worker dùng chung DB/artifact storage
uvicorn app.main:app --reload --port 8001
```

Trong terminal thứ hai, với cùng cấu hình môi trường:

```bash
cd ecom-recommendation
python -m app.infrastructure.worker
```

Worker riêng cần `TRAINING_EXECUTION=worker` và cấu hình database/storage dùng chung với API. Nếu chỉ chạy chế độ in-process/background, không cần worker riêng.

### Agent

```bash
cd ecom-agent
python -m venv .venv
# Kích hoạt virtualenv theo shell của bạn
python -m pip install -e ".[dev]"
# Đặt cấu hình trong .env.agent; provider host từ container dùng host.docker.internal
uvicorn app.main:app --reload --port 8002
```

Agent cần backend API và provider LLM khả dụng; `/health` chỉ xác nhận tiến trình phục vụ, không xác minh credentials/provider.

## Tài khoản và luồng demo

### Tạo admin đầu tiên

Tạo admin tương tác bằng lệnh:

```bash
docker compose exec backend python -m scripts.create_admin
```

Script yêu cầu nhập email, tên và mật khẩu; kiểm tra độ dài mật khẩu tối thiểu 12 ký tự và từ chối email đã tồn tại. Không có tài khoản/mật khẩu mặc định được cam kết trong repository. Khi chạy backend local, thực hiện tương đương từ `ecom-backend/` với môi trường đã cấu hình:

```bash
python -m scripts.create_admin
```

Compose không tự nạp dữ liệu demo; database mới chỉ có schema sau migration. Các lệnh demo/seed SQL nếu có cần được chạy rõ ràng theo hướng dẫn riêng, không được giả định tự động thực thi.

### Luồng commerce tham khảo

1. Tạo admin đầu tiên và đăng nhập.
2. Admin tạo danh mục/brand và phê duyệt hồ sơ seller.
3. Seller tạo sản phẩm và SKU, gửi duyệt; admin duyệt sản phẩm.
4. Customer đăng ký, thêm địa chỉ, chọn SKU vào giỏ và đặt COD.
5. Seller cập nhật tiến trình đơn; customer xác nhận đã nhận và gửi đánh giá.

### Recommendation MLOps

Admin có thể tạo dataset extraction, gửi training job, kiểm tra trạng thái job/model và kích hoạt hoặc rollback phiên bản qua API admin. Recommendation worker cần được cấu hình/chạy để xử lý job theo chế độ `worker`. Tạo/training model không đồng nghĩa model được tự kích hoạt; kiểm tra model active trước khi đánh giá kết quả gợi ý cho customer.

### AI Assistant

Agent API hỗ trợ gửi tin nhắn JSON (`POST /api/v1/chat/messages`), streaming SSE (`POST /api/v1/chat/messages/stream`), thực thi hành động HITL đã được người dùng xác nhận (`POST /api/v1/chat/actions/execute`), gửi đánh giá phản hồi (`POST /api/v1/chat/feedback`) và quản lý lịch sử hội thoại (`GET/DELETE /api/v1/chat/conversations`); mọi endpoint yêu cầu bearer access token hợp lệ và cấu hình provider LLM hỗ trợ OpenAI Responses API. Agent hỗ trợ ba chế độ theo vai trò: `customer`, `seller` và `admin`. Trên frontend, `ChatWidget` xác định danh sách chế độ được phép theo role của tài khoản đăng nhập (`customer` cho mọi user đã đăng nhập, thêm `seller` với role `SELLER` và `admin` với role `ADMIN`), cho phép chuyển chế độ trực tiếp trên widget, tự động gửi `page_context` từ URL hiện tại, hiển thị thẻ xác nhận hành động HITL và nút đánh giá phản hồi. Service `agent` được bật sẵn trong `docker-compose.yml` (cần có `ecom-agent/.env.agent`), hoặc có thể chạy local ở cổng 8002. Xem danh sách đầy đủ các tool của 3 chế độ, cơ chế HITL và hướng dẫn chạy evaluation tại [ecom-agent/README.md](ecom-agent/README.md).

## Kiểm thử và CI

Chạy từ thư mục tương ứng:

| Service | Lint / kiểm tra | Test / build |
|---|---|---|
| Backend | `ruff check --select E9,F63,F7,F82 app tests` (lint hẹp như CI) | `pytest -q`; kiểm tra migration: `python -m alembic upgrade head` rồi `python -m alembic downgrade base` trên DB kiểm thử phù hợp. |
| Agent | `ruff check --select E9,F63,F7,F82 app tests` | `pytest -q`; offline eval audit: `python -m app.eval.runner --mode offline --suite all`. |
| Recommendation | `ruff check app tests` | `pytest -q`. |
| Frontend | `npm run typecheck` | `npm test`; `npm run build`. |

GitHub Actions workflow `.github/workflows/ci.yml` chạy bốn job độc lập: backend, agent, recommendation và frontend. Ba job Python cài Python 3.12, cài package với extra `dev`, chạy Ruff và Pytest; backend có thêm migration smoke check trên SQLite. Job frontend dùng Node 22, `npm ci`, typecheck, Vitest và production build. Lint backend/agent hiện chỉ bật một số nhóm lỗi quan trọng, chưa phải toàn bộ Ruff rule set.

## Giới hạn và backlog

Phiên bản hiện tại chưa phải marketplace production hoàn chỉnh. Những phần dưới đây chưa được triển khai đầy đủ ở backend dù có thể có màn hình preview ở frontend:

- Thanh toán online (MoMo/VNPay/ngân hàng), đối soát COD, phí vận chuyển thực tế theo hãng vận chuyển, thuế và hóa đơn.
- Google OAuth, OTP, xác minh email gửi thật, khôi phục mật khẩu và 2FA.
- Quyền nhân viên seller chi tiết (RBAC động), KYC, khiếu nại seller và các luồng vi phạm đầy đủ.
- Đổi trả/hoàn tiền phía backend, chat real-time qua WebSocket, email/push notification ra kênh ngoài (hiện mới có thông báo in-app và nhắn tin REST), loyalty/điểm thưởng và voucher/flash sale phía backend.
- Guest cart đồng bộ server, upload media API (S3/MinIO cho ảnh sản phẩm/đánh giá), tìm kiếm ngữ nghĩa/SEO và báo cáo tài chính nâng cao.
- Hành động ghi tự động không cần xác nhận từ AI Assistant (hiện chỉ hỗ trợ 8 hành động HITL có xác nhận cho `customer`/`seller`, chưa có checkout tự động hay thao tác ghi ở chế độ `admin`), quan sát production/hardening hạ tầng, kiểm thử tải/bảo mật và promotion model có quality gate tự động.

COD là phương thức checkout hiện có (`FREE_SHIPPING`, chưa tính phí vận chuyển theo hãng, voucher, thuế hay commission). Recommendation MLOps có pipeline trích xuất dữ liệu (hỗ trợ Parquet staging), training, đánh giá offline theo thời gian, model registry và activation/rollback; model không tự trở thành model active sau training. Xem thêm [ecom-backend/README.md](ecom-backend/README.md), [ecom-recommendation/README.md](ecom-recommendation/README.md) và [ecom-agent/README.md](ecom-agent/README.md) để biết chi tiết.

## Tài liệu tham khảo

### Kiến trúc Agent, Prompt Caching & Evaluation
- OpenAI — Prompt Caching (tối ưu tiền tố tĩnh và giảm chi phí/độ trễ token): [Prompt Caching Guide](https://platform.openai.com/docs/guides/prompt-caching)
- OpenAI — Structured Outputs (ép schema JSON nghiêm ngặt cho phản hồi và tool calling): [Structured Outputs Guide](https://platform.openai.com/docs/guides/structured-outputs)
- Anthropic Engineering — Thiết kế kiến trúc Agent & tối ưu công cụ (Agent-Computer Interface): [Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents)
- Anthropic Engineering — Khung đánh giá Agent đa tầng (`pass@k` / `pass^k`, hybrid graders, transcript review): [Demystifying Evals for AI Agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)

### Hybrid Search, Query Embedding Caching & Concurrency
- Baeza-Yates, Gionis, Junqueira, Murdock, Plachouras & Silvestri (SIGIR 2007) — *The Impact of Caching on Search Engines* (phân phối Zipf của truy vấn và hiệu quả caching tầng trung gian trong công cụ tìm kiếm).
- Cormack, Clarke & Büttcher (SIGIR 2009) — *Reciprocal Rank Fusion outperforms Condorcet and Individual Rank Learning Methods* (nền tảng thuật toán RRF với $k=60$ trong tìm kiếm lai).
- Fu Bang (ACL NLP-OSS 2023) — *GPTCache: An Open-Source Semantic Cache for LLM Applications Enabling Faster Answers and Cost Savings* ([ACL Anthology](https://aclanthology.org/2023.nlposs-1.24/)).
- Waris Gill, Ali Anwar & Muhammad Ali Gulzar (2024, IEEE IPDPS) — *MeanCache: User-Centric Semantic Cache for Large Language Model Based Web Services* ([arXiv:2403.02694](https://arxiv.org/abs/2403.02694)).
- Jin et al. (2024) — *RAGCache: Efficient Knowledge Caching for Retrieval-Augmented Generation* ([arXiv:2404.12457](https://arxiv.org/abs/2404.12457)).
- Proximity (2025) — *Leveraging Approximate Caching for Faster Retrieval-Augmented Generation* ([arXiv:2503.05530](https://arxiv.org/abs/2503.05530)).
- Vattani, Chierichetti & Lowenstein (VLDB 2015) — *Optimal Probabilistic Cache Stampede Prevention* (thuật toán XFetch & bài toán Cache Stampede / Thundering Herd).

### HTTP Connection Pooling & Vòng đời Dịch vụ
- HTTPX Official Documentation — Tái sử dụng kết nối TCP/TLS và cấu hình `httpx.Limits`: [Clients](https://www.python-httpx.org/advanced/clients/), [Resource Limits](https://www.python-httpx.org/advanced/resource-limits/)
- FastAPI Official Documentation — Quản lý tài nguyên dùng chung theo vòng đời ứng dụng: [Lifespan Events](https://fastapi.tiangolo.com/advanced/events/)

https://sreference.com/latency-percentiles/
https://arxiv.org/pdf/2411.15594
https://huggingface.co/learn/cookbook/en/llm_judge
https://deepeval.com/blog/llm-as-a-judge
