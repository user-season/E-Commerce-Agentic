# Chạy hệ thống theo sơ đồ

## Chạy pipeline realtime

```powershell
docker compose up --build
```

Các cổng chính:

- Redpanda/Kafka: `localhost:9092`
- PostgreSQL: `localhost:5432`
- Consumer metrics: `localhost:8001/metrics`
- Model service: `localhost:8000/health`
- Agent service: `localhost:8010/health`
- Nova Market: `localhost:5173`
- Operations UI: `localhost:5173/ops`
- Commerce API: `localhost:4000/docs`
- Prometheus: `localhost:9090`
- Grafana: `localhost:3000`
- MLflow: `localhost:5000`

## Chạy riêng giao diện React

```powershell
cd ui
npm.cmd install
npm.cmd run dev
```

Giao diện chạy ở `http://localhost:5173` và proxy API đến:

- `/api` -> `localhost:4000`
- `/agent` -> `localhost:8010`
- `/dashboard` -> `localhost:8010`
- `/demo` -> `localhost:8010`
- `/analyze` -> `localhost:8010`

Tài khoản local demo:

- Customer: `customer@example.com` / `Customer12345`
- Seller: `seller@example.com` / `Seller12345`
- Admin: `admin@example.com` / `Admin12345`

## Sinh các kịch bản lỗi

Đổi scenario trong tab `Live Demo` của UI hoặc gọi Agent Service:

- `normal`
- `payment_failure`
- `invalid_data`
- `late_event`
- `duplicate_event`

Ví dụ đổi sang payment spike:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8010/demo/scenario `
  -ContentType "application/json" `
  -Body '{"mode":"payment_failure"}'
```

Xem tổng quan vận hành và chất lượng dữ liệu:

```powershell
Invoke-RestMethod http://localhost:8010/operations/overview
Invoke-RestMethod http://localhost:8010/quality/summary
```

## Tạo incident report bằng agent

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8010/analyze `
  -ContentType "application/json" `
  -Body '{"alert_type":"auto","lookback_minutes":15}'
```

Agent sẽ đọc PostgreSQL, tổng hợp bằng chứng từ bảng clean/invalid/predictions,
tham chiếu runbook và ghi kết quả vào bảng `incident_reports`.

## Train model MLOps

Sau khi pipeline đã có ít nhất 50 bản ghi clean và có cả giao dịch thành công
lẫn thất bại:

```powershell
docker compose --profile training run --rm mlops-trainer
```

Trainer sẽ:

- đọc `clean_transaction_events`;
- train baseline logistic regression;
- log metrics/model vào MLflow;
- register model tên `payment_failure_classifier` trong MLflow Model Registry;
- xuất artifact vào `models/payment_failure_model.joblib`;
- xuất metadata vào `models/payment_failure_model.json`.

Khởi động lại model service để dùng artifact mới:

```powershell
docker compose up --build -d model-service consumer
```
