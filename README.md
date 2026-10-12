# Nova Market - Multi-vendor Ecommerce & Streaming Observability

Ứng dụng sàn thương mại điện tử đa người bán kết hợp hệ thống streaming giao dịch theo thời gian thực. Dự án gồm đầy đủ luồng Guest, Customer, Seller và Admin; các giao dịch checkout được phát vào Kafka để kiểm soát chất lượng dữ liệu, dự đoán rủi ro, giám sát và phân tích sự cố bằng Agentic AI.


## Chức năng thương mại điện tử

- Guest tìm kiếm/lọc sản phẩm, xem chi tiết, dùng giỏ hàng local và guest checkout.
- Customer đăng ký, đăng nhập JWT, refresh token, quản lý hồ sơ, mật khẩu, địa chỉ và điểm thưởng.
- Giỏ hàng đồng bộ theo tài khoản, wishlist, voucher, lựa chọn vận chuyển và phương thức thanh toán.
- Checkout đa gian hàng có transaction, khóa tồn kho và idempotency để ngăn đơn trùng.
- Theo dõi/hủy đơn, lịch sử trạng thái, thông báo, đánh giá và yêu cầu trả hàng.
- Seller đăng ký gian hàng, quản lý catalog/variant/SKU/tồn kho, xử lý đơn và xem doanh thu.
- Admin quản lý user, xét duyệt gian hàng/sản phẩm, xem GMV, phí nền tảng và hàng đợi xử lý.
- Chat Customer-Seller, audit log và RBAC cho các API nhạy cảm.

## Chức năng dữ liệu và vận hành

- Producer mô phỏng năm kịch bản và phát event vào Kafka topic `transaction_events`.
- Backend commerce phát event của đơn hàng thật vào cùng pipeline sau checkout.
- Consumer lưu raw event, validate, loại trùng, phân loại dữ liệu sạch/lỗi và trích xuất feature.
- Model Service dự đoán rủi ro thanh toán bằng model đã train hoặc heuristic fallback.
- Payment Risk MLOps kiểm tra recall/ROC-AUC trước khi phát hành model và lưu mã lý do cho từng dự đoán.
- Demand Forecast MLOps dự báo nhu cầu SKU theo 7/14/30 ngày và đề xuất lượng nhập hàng cho Seller.
- Prometheus, Grafana và Alertmanager giám sát pipeline, model và Agent Service.
- Operations Agent phân tích evidence, chất lượng dữ liệu và tạo incident report.
- Customer Support Agent tra cứu đơn theo đúng tài khoản; Seller Copilot tổng hợp đơn, tồn kho, dự báo và đánh giá xấu.
- Agent dùng Gemini khi có API key và tự chuyển sang rule-based fallback khi provider không khả dụng.

## Kiến trúc hệ thống

```mermaid
flowchart LR
    Guest[Guest] --> UI[React Commerce UI]
    Customer[Customer] --> UI
    Seller[Seller] --> UI
    Admin[Admin] --> UI
    UI -->|REST + JWT| API[Commerce API]
    API --> CommerceDB[(Commerce tables)]
    API -->|Order events| Kafka[Kafka]
    Producer[Transaction Simulator] -->|Synthetic events| Kafka
    Kafka --> Consumer[Streaming Consumer]

    Consumer --> Raw[(raw_transaction_events)]
    Consumer --> Validate{Validate and deduplicate}
    Validate -->|Valid| Clean[(clean_transaction_events)]
    Validate -->|Invalid, late or duplicate| Invalid[(invalid_transaction_events)]

    Consumer -->|Features| Model[Model Service]
    Model -->|Risk prediction| Consumer
    Consumer --> Predictions[(transaction_predictions)]

    Trainer[MLOps Trainer] -->|Read training data| Clean
    Trainer --> MLflow[MLflow]
    MLflow --> MinIO[(MinIO artifacts)]
    MLflow --> Release[Versioned Bento release]
    Release --> Model

    ForecastTrainer[Demand Forecast Trainer] --> CommerceDB
    ForecastTrainer --> MLflow
    ForecastTrainer --> Forecasts[(demand_forecasts)]
    Forecasts --> API

    Consumer -->|Metrics| Prometheus[Prometheus]
    Model -->|Metrics| Prometheus
    Agent -->|Metrics| Prometheus
    Prometheus --> Grafana[Grafana]
    Prometheus --> Alertmanager[Alertmanager]
    Alertmanager -->|Webhook| Agent[Agent Service]

    Agent --> Clean
    Agent --> Invalid
    Agent --> Predictions
    Agent --> Incidents[(incident_reports)]
    API -->|Scoped context| Agent
    Agent --> Interactions[(agent_interactions)]
    Agent -. Optional .-> Gemini[Gemini]
    Agent -. Optional .-> Slack[Slack]

    UI -->|Operations at /ops| Agent
```

Luồng xử lý chính:

1. Người dùng thao tác trên React UI; Commerce API xác thực vai trò và ghi dữ liệu nghiệp vụ trong PostgreSQL.
2. Checkout khóa các dòng tồn kho, tạo đơn theo từng gian hàng và phát transaction event vào Kafka.
3. Consumer lưu raw event, kiểm tra dữ liệu, gọi Model Service và lưu clean/invalid/prediction.
4. Prometheus thu thập metrics; Alertmanager chuyển cảnh báo đang firing đến Agent Service.
5. Agent Service kết hợp cảnh báo, dữ liệu PostgreSQL và runbook để tạo incident report.

## Công nghệ

| Nhóm | Công nghệ |
| --- | --- |
| Streaming | Apache Kafka 4.3.1, confluent-kafka |
| Backend | Python 3.11, FastAPI, Uvicorn, PyJWT, Argon2 |
| Database | PostgreSQL 15 |
| Machine learning | scikit-learn, pandas, joblib |
| MLOps | MLflow 3.10.1, MinIO/S3, BentoML 1.4.39 |
| Observability | Prometheus, Grafana, Alertmanager |
| Agentic AI | Gemini API, rule-based fallback, runbook |
| Frontend | React 18, Vite, Recharts, Lucide React |
| Triển khai cục bộ | Docker Compose |

## Yêu cầu

- Docker Desktop hoặc Docker Engine có Docker Compose v2.
- Git nếu cần clone dự án.
- Gemini API key và Slack webhook là tùy chọn; pipeline vẫn chạy khi không cấu hình hai giá trị này.

Node.js và Python cục bộ chỉ cần thiết khi chạy test hoặc phát triển từng service ngoài Docker.

## Khởi chạy nhanh

### 1. Tạo file cấu hình

PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Có thể để trống `GEMINI_API_KEY` và `SLACK_WEBHOOK_URL` khi chạy demo cơ bản.

### 2. Khởi động hệ thống

```bash
python scripts/init_mlops_secrets.py
docker compose up -d --build
```

Kiểm tra trạng thái container:

```bash
docker compose ps
```

Theo dõi log của pipeline:

```bash
docker compose logs -f producer consumer model-service agent-service
```

Lần khởi động đầu có thể mất vài phút để tải image và build các service.

### 3. Mở giao diện

| Dịch vụ | Địa chỉ | Ghi chú |
| --- | --- | --- |
| Nova Market | http://localhost:5173 | Cửa hàng, Customer, Seller và Admin |
| Operations UI | http://localhost:5173/ops | Dashboard streaming và Agent |
| Grafana | http://localhost:3000 | Tài khoản demo `admin` / `admin` |
| Prometheus | http://localhost:9090 | Metrics và trạng thái alert |
| Alertmanager | http://localhost:9093 | Quản lý alert |
| Agent Service | http://localhost:8010/docs | Swagger API |
| Model Service | http://localhost:8000/docs | Swagger API |
| Commerce API | http://localhost:4000/docs | Swagger API cho nghiệp vụ sàn |
| Producer Control API | http://localhost:8020/health | Trạng thái scenario |
| Consumer metrics | http://localhost:8001/metrics | Prometheus exposition |
| PostgreSQL | `localhost:5432` | Database `ecommerce_streaming` |
| Kafka | `localhost:9092` | Topic `transaction_events` |

MLflow requires authentication at http://localhost:5000. MinIO console: http://localhost:9001. See [MLOps runbook](docs/mlops-production.md).

Kiểm tra nhanh:

```powershell
Invoke-RestMethod http://localhost:8010/health
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8020/health
Invoke-RestMethod http://localhost:4000/health
```

Tài khoản demo được bootstrap khi backend khởi động:

| Vai trò | Email | Mật khẩu |
| --- | --- | --- |
| Customer | `customer@example.com` | `Customer12345` |
| Seller | `seller@example.com` | `Seller12345` |
| Admin | `admin@example.com` | `Admin12345` |

Các thông tin này chỉ dành cho local demo. Hãy thay toàn bộ mật khẩu và `JWT_SECRET` trước khi triển khai môi trường khác.

## Kịch bản demo

Có thể đổi scenario trong màn hình Live Demo hoặc gọi API của Agent Service.

| Mode | Hành vi mô phỏng |
| --- | --- |
| `normal` | Phân phối giao dịch thông thường |
| `payment_failure` | Tăng mạnh thanh toán thất bại, chủ yếu qua `e_wallet` |
| `invalid_data` | Sinh dữ liệu thiếu hoặc sai giá trị |
| `late_event` | Sinh event có thời gian cũ hơn ngưỡng xử lý |
| `duplicate_event` | Phát lại `event_id` gần nhất để kiểm tra idempotency |

Ví dụ bật kịch bản thanh toán thất bại:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8010/demo/scenario `
  -ContentType "application/json" `
  -Body '{"mode":"payment_failure"}'
```

Trả hệ thống về trạng thái bình thường:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8010/demo/scenario `
  -ContentType "application/json" `
  -Body '{"mode":"normal"}'
```

Xem tổng quan vận hành và chất lượng dữ liệu trong 15 phút gần nhất:

```powershell
Invoke-RestMethod "http://localhost:8010/operations/overview?lookback_minutes=15"
Invoke-RestMethod "http://localhost:8010/quality/summary?lookback_minutes=15&limit=10"
```

Yêu cầu Agent phân tích thủ công và tạo incident report:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8010/analyze `
  -ContentType "application/json" `
  -Body '{"alert_type":"auto","lookback_minutes":15}'
```

## API chính

### Commerce API - cổng 4000

| Nhóm | Prefix | Chức năng |
| --- | --- | --- |
| Authentication | `/api/v1/auth` | Register, login, refresh, logout, profile, password |
| Catalog | `/api/v1/catalog` | Facet, tìm kiếm, lọc và chi tiết sản phẩm |
| Customer | `/api/v1/cart`, `/api/v1/checkout`, `/api/v1/orders` | Giỏ hàng, checkout, đơn hàng |
| Customer utilities | `/api/v1/addresses`, `/api/v1/wishlist`, `/api/v1/notifications` | Địa chỉ, yêu thích, thông báo |
| Seller | `/api/v1/seller` | Store, product, inventory, order, finance, voucher |
| Admin | `/api/v1/admin` | Dashboard, user, moderation, return queue |
| Assistants | `/api/v1/assistants` | Customer Support Agent và Seller Copilot có RBAC |

Các endpoint mới đáng chú ý:

- `POST /api/v1/assistants/customer-support`: tra cứu đơn của Customer và đề xuất thao tác cần xác nhận.
- `POST /api/v1/assistants/seller-copilot`: phân tích chỉ số gian hàng, tồn kho, dự báo và đánh giá xấu.
- `GET /api/v1/seller/forecasts`: dự báo 7/14/30 ngày và đề xuất nhập hàng theo SKU.

OpenAPI đầy đủ và payload mẫu có tại http://localhost:4000/docs.

### Agent Service - cổng 8010

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| `GET` | `/health` | Kiểm tra database, Gemini và Slack |
| `GET` | `/metrics` | Metrics của Agent Service |
| `POST` | `/agent/chat` | Hỏi đáp dựa trên dữ liệu dashboard |
| `POST` | `/alerts/prometheus` | Nhận webhook từ Alertmanager |
| `POST` | `/analyze` | Phân tích thủ công và lưu incident |
| `GET` | `/snapshot` | Evidence và assessment tức thời |
| `GET` | `/reports` | Danh sách incident report |
| `GET` | `/operations/overview` | KPI vận hành của pipeline |
| `GET` | `/quality/summary` | Thống kê lỗi chất lượng dữ liệu |
| `GET` | `/dashboard/revenue` | Dữ liệu dashboard doanh thu |
| `GET`, `POST` | `/demo/scenario` | Đọc hoặc đổi kịch bản mô phỏng |
| `GET` | `/demo/events` | Event gần nhất |
| `GET` | `/demo/timeseries` | Chuỗi thời gian cho Live Demo |
| `POST` | `/demo/reset` | Xóa dữ liệu demo trong các bảng nghiệp vụ |

`POST /demo/reset` là thao tác xóa dữ liệu. Chỉ sử dụng trong môi trường demo.

### Model Service - cổng 8000

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| `GET` | `/health` | Model name, version và loại model đang dùng |
| `GET` | `/metrics` | Metrics dự đoán và độ trễ |
| `POST` | `/predict` | Trả về prediction, risk score, risk level và reason codes |

## Dữ liệu lưu trữ

| Bảng | Nội dung |
| --- | --- |
| `users`, `refresh_tokens`, `addresses` | Tài khoản, phiên đăng nhập và sổ địa chỉ |
| `stores`, `categories`, `brands` | Gian hàng và taxonomy catalog |
| `products`, `product_variants`, `product_images` | Sản phẩm, SKU, giá và tồn kho |
| `carts`, `cart_items`, `wishlists` | Giỏ hàng và sản phẩm yêu thích |
| `orders`, `order_items`, `order_status_history` | Đơn hàng transactional và lịch sử trạng thái |
| `vouchers`, `reviews`, `return_requests` | Khuyến mãi, đánh giá và trả hàng |
| `notifications`, `conversations`, `messages` | Thông báo và chat |
| `audit_logs` | Nhật ký thao tác quản trị/nghiệp vụ |
| `raw_transaction_events` | Payload nguyên bản nhận từ Kafka |
| `clean_transaction_events` | Giao dịch hợp lệ, duy nhất theo `event_id` |
| `invalid_transaction_events` | Event lỗi, đến trễ hoặc trùng lặp |
| `transaction_predictions` | Kết quả dự đoán và phiên bản model |
| `demand_forecasts` | Dự báo nhu cầu SKU, khoảng bất định và đề xuất nhập hàng |
| `agent_interactions` | Lịch sử hỏi đáp, tool và action được Agent đề xuất |
| `incident_reports` | Báo cáo sự cố do Agent Service tạo |

Schema streaming nằm trong `database/01-init.sql`; schema commerce nằm trong `database/02-commerce.sql`. Backend cũng chạy migration idempotent khi khởi động để hỗ trợ volume hiện có.

## MLOps: training and deployment

The model lifecycle is now training → MLflow/MinIO → quality gate → versioned Bento archive → immutable image → smoke test → deployment/rollback.

Set `SOURCE_REVISION` to the reviewed source commit or archive SHA256 before training:

```powershell
$env:SOURCE_REVISION = "<reviewed-commit-or-source-sha256>"
docker compose --profile training run --rm mlops-trainer
```

Select the actual numeric registry version and package it (example: version 3):

```powershell
New-Item -ItemType Directory -Force releases | Out-Null
docker compose --profile release run --rm model-packager python -m mlops.package_model --version 3 --output /releases
```

Demand forecasting separates training from publication (replace version 2 below):

```powershell
docker compose --profile training run --rm demand-forecast-trainer
docker compose --profile training run --rm demand-forecast-trainer python -m mlops.batch_forecast --version 2
```

Training no longer overwrites a shared model file. Restarting the serving container does not deploy a new model. Default Compose is a demo with explicit heuristic fallback; production uses a verified image and `docker-compose.production.yml`.

Follow the [production runbook](docs/mlops-production.md) for authentication, old-volume migration, first deployment, rollback and validation limitations.

## Cấu hình môi trường

Các biến trong `.env.example`:

| Biến | Bắt buộc | Mô tả |
| --- | --- | --- |
| `GEMINI_API_KEY` | Không | Bật phân tích và chat bằng Gemini |
| `GEMINI_MODEL` | Không | Tên model Gemini; đã có giá trị mặc định |
| `SLACK_WEBHOOK_URL` | Không | Gửi incident tới Slack |
| `ENABLE_BACKGROUND_POLLING` | Không | Bật Operations Agent tự kiểm tra anomaly theo chu kỳ |
| `POLLING_INTERVAL_MINUTES` | Không | Chu kỳ polling, tối thiểu một phút |
| `CORS_ALLOW_ORIGINS` | Không | Danh sách origin được phép gọi API |
| `JWT_SECRET` | Có ở môi trường thật | Khóa ký access token |
| `ACCESS_TOKEN_MINUTES` | Không | Thời hạn access token |
| `REFRESH_TOKEN_DAYS` | Không | Thời hạn refresh token |
| `BOOTSTRAP_*` | Không | Tài khoản demo được tạo lúc khởi động |

`BOOTSTRAP_DEMO_DATA=true` chỉ nên dùng cho local/demo; production phải đặt `false`.

Không commit file `.env` hoặc khóa bí mật lên repository.

## Kiểm thử và phát triển

Chạy unit test Python ngoài Docker:

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -r consumer/requirements.txt -r agent_service/requirements.txt -r backend/requirements.txt -r model_service/requirements.txt
python -m pytest -q
```

Build giao diện:

```bash
cd ui
npm ci
npm run build
```

Chạy riêng giao diện ở chế độ phát triển:

```bash
cd ui
npm run dev
```

Vite proxy `/api` sang Commerce API tại `localhost:4000`; dashboard, demo và agent được chuyển sang Agent Service tại `localhost:8010`.

## Cấu trúc thư mục

```text
.
|-- producer/           # Sinh giao dịch và API điều khiển scenario
|-- consumer/           # Kafka consumer, validation, feature engineering
|-- model_service/      # API dự đoán realtime
|-- mlops/              # Train model và ghi experiment vào MLflow
|-- agent_service/      # Alert analysis, incident, dashboard và agent chat
|-- backend/            # Commerce API, JWT/RBAC và nghiệp vụ đa người bán
|-- ui/                 # Nova Market tại / và Operations UI tại /ops
|-- database/           # Streaming schema và commerce schema
|-- prometheus/         # Scrape config và alert rules
|-- alertmanager/       # Routing alert tới Agent Service
|-- grafana/            # Provisioning và dashboard
|-- shared/             # Feature contract, training và inference dùng chung
|-- infra/              # MLflow auth, PostgreSQL metadata và MinIO
|-- scripts/            # Secrets, migration và deploy/rollback
|-- releases/           # Bento archive và manifests (gitignored)
|-- tests/              # Unit test Python
|-- docs/               # Hướng dẫn vận hành, demo và roadmap
`-- docker-compose.yml  # Điều phối toàn bộ hệ thống
```

## Dừng và làm sạch hệ thống

Dừng container nhưng giữ dữ liệu:

```bash
docker compose down
```

Xóa cả container và volume dữ liệu:

```bash
docker compose down -v
```

Lệnh `down -v` xóa dữ liệu PostgreSQL, Grafana, Prometheus, Alertmanager và MLflow đang lưu trong Docker volume.

## Giới hạn hiện tại

Hệ thống hiện phù hợp với môi trường local/demo, chưa phải cấu hình production. Các giới hạn chính gồm:

- Kafka đang chạy một broker và không bật xác thực hoặc mã hóa.
- Social login, email/SMS thật và xác minh danh tính người bán chưa kết nối provider ngoài.
- Payment gateway và 3PL hiện mới là contract/trạng thái nội bộ, chưa gọi API ngân hàng hoặc hãng vận chuyển thật.
- Media dùng URL; production cần object storage, kiểm tra file và CDN.
- Schema hiện dùng SQL idempotent; production nhiều môi trường nên chuyển sang migration có version như Alembic.
- Chưa có Schema Registry, dead-letter topic và cơ chế replay event lỗi.
- Chưa có distributed tracing và đo consumer lag trực tiếp từ Kafka.
- Model monitoring mới tập trung vào prediction metrics, chưa đánh giá drift và hiệu năng theo ground truth.
- Incident chưa có vòng đời acknowledge/resolve và chống trùng theo fingerprint.
- Credential Grafana/PostgreSQL trong Compose chỉ dành cho local demo.

Chi tiết chức năng và hướng phát triển tiếp theo xem tại [docs/system-functions-and-roadmap.md](docs/system-functions-and-roadmap.md).

## Tài liệu

- [Hướng dẫn chạy hệ thống](docs/run-system.md)
- [Kịch bản demo](docs/demo-guide.md)
- [Mô tả chức năng và roadmap](docs/system-functions-and-roadmap.md)
