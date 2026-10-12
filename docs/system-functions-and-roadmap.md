# Mô tả chức năng hệ thống và phần bổ sung thực tế

## 1. Chức năng đang có

### Sàn thương mại điện tử đa người bán

Commerce API và React UI hiện hỗ trợ bốn nhóm vai trò:

- Guest: duyệt/tìm kiếm/lọc sản phẩm, giỏ hàng local và guest checkout.
- Customer: JWT login, địa chỉ, giỏ hàng đồng bộ, wishlist, checkout, đơn hàng, đánh giá, trả hàng và thông báo.
- Seller: gian hàng, sản phẩm/SKU, tồn kho, xử lý trạng thái đơn, voucher và báo cáo tài chính.
- Admin: quản lý user, xét duyệt seller/product, GMV, phí nền tảng và hàng đợi trả hàng.

Checkout dùng PostgreSQL transaction, khóa tồn kho, idempotency key và phát order event vào Kafka. Các thao tác quan trọng có audit log; mật khẩu dùng Argon2 và phiên đăng nhập dùng access/refresh token.

### Sinh dữ liệu giao dịch

`producer` giả lập giao dịch thương mại điện tử và đẩy vào Kafka topic `transaction_events`.

Các kịch bản đã hỗ trợ:

- `normal`: giao dịch ổn định.
- `payment_failure`: tăng tỷ lệ thanh toán thất bại, tập trung vào `e_wallet`.
- `invalid_data`: sinh payload thiếu/sai dữ liệu.
- `late_event`: sinh event đến trễ quá ngưỡng xử lý.
- `duplicate_event`: sinh trùng `event_id` để kiểm thử idempotency và chất lượng dữ liệu.

### Streaming và xử lý dữ liệu

`consumer` đọc dữ liệu từ Kafka, ghi raw event, kiểm tra schema, chuẩn hóa dữ liệu, tách dữ liệu hợp lệ và dữ liệu lỗi.

Các nhóm dữ liệu chính:

- `raw_transaction_events`: payload gốc nhận từ Kafka.
- `clean_transaction_events`: giao dịch hợp lệ dùng cho dashboard, ML và phân tích.
- `invalid_transaction_events`: dữ liệu lỗi như thiếu field, sai trạng thái, sai tổng tiền, late event, duplicate event.
- `transaction_predictions`: kết quả dự đoán rủi ro thanh toán thất bại.

### MLOps và model serving

`mlops` train baseline model bằng dữ liệu sạch, log vào MLflow và xuất artifact model.

`model_service` phục vụ endpoint:

- `GET /health`: trạng thái model.
- `GET /metrics`: Prometheus metrics.
- `POST /predict`: dự đoán `risk_score`, `risk_level`, `prediction` cho từng giao dịch.

Nếu chưa có model artifact, service dùng heuristic fallback để hệ thống vẫn chạy được.

### Dashboard và báo cáo

`agent-service` cung cấp API dashboard:

- `GET /dashboard/revenue`: doanh thu theo ngày, khu vực, danh mục.
- `GET /demo/events`: event mới nhất gồm valid/invalid/prediction.
- `GET /demo/timeseries`: bucket realtime theo phút.
- `GET /reports`: danh sách incident report.

`ui` React hiển thị:

- KPI doanh thu, số đơn, AOV, tăng trưởng.
- Biểu đồ doanh thu theo ngày.
- Doanh thu theo khu vực.
- Tỷ trọng và xếp hạng danh mục.
- Live Demo điều khiển scenario.
- Agent chat hỗ trợ hỏi đáp dữ liệu dashboard.

### Monitoring, alert và agentic AI

Hệ thống có Prometheus, Grafana, Alertmanager và Agent Service.

Agent Service hỗ trợ:

- `POST /alerts`: nhận alert từ hệ thống ngoài.
- `POST /alerts/prometheus`: nhận webhook từ Alertmanager.
- `POST /analyze`: phân tích thủ công theo lookback window.
- `GET /snapshot`: lấy evidence và assessment tức thời.
- Lưu incident vào `incident_reports`.
- Gửi Slack webhook nếu cấu hình `SLACK_WEBHOOK_URL`.
- Dùng Gemini nếu có `GEMINI_API_KEY`, fallback bằng rule-based analysis nếu không có.

## 2. Chức năng vừa bổ sung

### Kiểm thử duplicate event

Producer có thêm scenario `duplicate_event`. Khi bật mode này, producer sẽ phát lại `event_id` gần nhất với xác suất cao để mô phỏng lỗi thường gặp trong streaming system: retry producer, exactly-once chưa hoàn chỉnh, hoặc message được publish lại.

### Ghi nhận duplicate như lỗi chất lượng dữ liệu

Consumer vẫn đảm bảo idempotency bằng `ON CONFLICT (event_id) DO NOTHING`, đồng thời ghi duplicate vào `invalid_transaction_events` với:

- `error_type = 'duplicate_event'`
- `error_message = 'event_id already exists in clean_transaction_events'`

Việc này giúp hệ thống không chỉ bỏ qua duplicate mà còn đo được duplicate rate, phù hợp hơn với vận hành thực tế.

### API tổng quan vận hành

Agent Service có thêm:

```text
GET /operations/overview?lookback_minutes=15
```

API trả về:

- số raw events, clean events, invalid events;
- số prediction và incident report;
- timestamp xử lý gần nhất;
- tỷ lệ thanh toán thất bại;
- doanh thu thành công;
- invalid rate;
- prediction coverage;
- high-risk rate;
- average risk score.

### API chất lượng dữ liệu

Agent Service có thêm:

```text
GET /quality/summary?lookback_minutes=15&limit=10
```

API trả về:

- tổng raw events;
- tổng invalid events;
- invalid rate;
- số duplicate events;
- số late events;
- top lỗi theo `error_type` và thời điểm xuất hiện gần nhất.

## 3. Các chức năng nên bổ sung tiếp để đạt chuẩn dự án thực tế hơn

### Bảo mật và phân quyền nâng cao

- Commerce API đã có JWT, refresh token và RBAC cho `customer`, `seller`, `admin`.
- Cần bổ sung authentication riêng cho Agent Service và quyền `viewer`, `operator`, `admin` ở Operations UI.
- Không cho gọi `/demo/reset` hoặc đổi scenario nếu không có quyền vận hành.
- Đưa secret production vào secret manager và tắt toàn bộ bootstrap account demo.

### Data contract và schema governance

- Dùng schema registry hoặc contract version cho event.
- Thêm `schema_version` trong transaction event.
- Lưu lỗi schema theo phiên bản để dễ truy vết producer nào phát lỗi.

### Dead-letter queue

- Đẩy invalid event vào Kafka topic riêng như `transaction_events_dlq`.
- Cho phép replay DLQ sau khi sửa dữ liệu.
- Gắn correlation id để truy vết end-to-end.

### Observability sâu hơn

- Bổ sung OpenTelemetry trace giữa producer, consumer, model service và agent service.
- Theo dõi consumer lag thật từ Kafka thay vì chỉ dựa vào event count.
- Thêm SLO như processing latency p95, model latency p95, invalid rate threshold.

### Model monitoring

- Theo dõi drift của feature như `payment_method`, `province`, `total_amount`.
- So sánh prediction với payment failure thực tế.
- Lưu model version cho từng prediction và tạo báo cáo performance theo version.
- Tự động trigger retraining khi drift hoặc performance giảm.

### Quản trị sự cố

- Thêm incident lifecycle: `open`, `acknowledged`, `resolved`.
- Ghi người xử lý, thời gian ack, thời gian resolve.
- Cho phép comment nội bộ trên incident report.
- Liên kết incident với alert fingerprint để tránh tạo nhiều report trùng.

### Dashboard vận hành

- Thêm màn hình System Health dùng `/operations/overview`.
- Thêm màn hình Data Quality dùng `/quality/summary`.
- Hiển thị trạng thái từng service: Kafka, Postgres, consumer, model, agent, Prometheus.

### CI/CD và kiểm thử

- Thêm pipeline chạy unit test, lint, build Docker image.
- Thêm integration test bằng docker compose profile test.
- Thêm contract test cho payload Kafka.
- Thêm seed data để demo nhất quán.

### Kiến trúc dữ liệu

- Tách bảng fact/dimension nếu cần phân tích BI lâu dài.
- Lưu raw data theo ngày vào data lake như MinIO.
- Thêm retention policy cho raw, invalid và prediction logs.

## 4. Gợi ý demo sau khi bổ sung

Chạy hệ thống:

```powershell
docker compose up --build
```

Bật kịch bản duplicate:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8010/demo/scenario `
  -ContentType "application/json" `
  -Body '{"mode":"duplicate_event"}'
```

Xem tổng quan vận hành:

```powershell
Invoke-RestMethod http://localhost:8010/operations/overview
```

Xem chất lượng dữ liệu:

```powershell
Invoke-RestMethod http://localhost:8010/quality/summary
```
