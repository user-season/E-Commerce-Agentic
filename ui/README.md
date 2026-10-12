# DoanhThu.AI - Dashboard phân tích bán hàng có Agent AI

Dashboard React + Vite đọc dữ liệu thật từ PostgreSQL thông qua Agent Service. UI không kết nối database trực tiếp; trình duyệt gọi `/dashboard/revenue`, Vite proxy chuyển request tới Agent Service, và service tổng hợp từ bảng `clean_transaction_events`.

## Chạy thử

```bash
npm install
npm run dev
```

Mở địa chỉ hiển thị trong terminal, mặc định là `http://localhost:5173`.

Khi chạy bằng Docker Compose, UI dùng biến `VITE_AGENT_TARGET=http://agent-service:8010`. Khi chạy local, proxy mặc định tới `http://localhost:8010`.

## Build production

```bash
npm run build
npm run preview
```

## Nguồn dữ liệu

Endpoint chính:

```text
GET /dashboard/revenue?lookback_days=30
```

Backend trả về:

```text
daily       Doanh thu, đơn hàng và lợi nhuận ước tính theo ngày
by_region   Tổng hợp theo province
by_product  Tổng hợp theo category
meta        Nguồn dữ liệu, khoảng thời gian và bộ lọc doanh thu
```

Doanh thu chỉ tính giao dịch `payment_status = 'success'`. Lợi nhuận là ước tính theo biên lợi nhuận từng danh mục vì bảng nguồn hiện chưa lưu giá vốn.

## Cấu trúc dự án

```text
src/
  services/dashboardApi.js  Client gọi Agent Service và chuẩn hóa payload
  agent/analyzeAgent.js     Thống kê, phát hiện bất thường, sinh insight và báo cáo
  components/
    KpiCard.jsx
    RevenueTrendChart.jsx
    RegionBarChart.jsx
    ProductDonut.jsx
    TopProductsTable.jsx
    AgentPanel.jsx
  App.jsx                   Layout dashboard, trạng thái loading/error/empty
```
