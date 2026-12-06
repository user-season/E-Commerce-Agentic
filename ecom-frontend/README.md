# NAOH Frontend

Ứng dụng web marketplace NAOH được xây dựng bằng React 19, TypeScript, Vite 6 và React Router 7. Frontend kết nối commerce API FastAPI qua HTTP; dữ liệu catalog, tài khoản, giỏ hàng đã đăng nhập và đơn hàng không được giả lập sẵn trong UI. Khi database chưa có dữ liệu, danh sách tương ứng có thể rỗng.

## Yêu cầu

- Node.js 22+ và npm.
- `ecom-backend` đang chạy tại `http://localhost:8000` hoặc URL được cấu hình.
- Dịch vụ `ecom-agent` chỉ cần khi thử chức năng chat; backend và agent phải được cấu hình riêng.

## Cài đặt và chạy

Từ thư mục `ecom-frontend/`:

```bash
npm ci
npm run dev
```

Mặc định Vite phục vụ tại `http://localhost:5173`. Các lệnh kiểm tra:

```bash
npm run typecheck
npm test
npm run build
```

`npm test` chạy Vitest; `npm run build` chạy TypeScript build rồi Vite production build. Không có script lint riêng trong `package.json` hiện tại.

## Cấu hình API

Tạo `ecom-frontend/.env` nếu cần ghi đè mặc định:

```dotenv
VITE_API_BASE_URL=http://localhost:8000/api/v1
AGENT_PROXY_TARGET=http://localhost:8002
```

`VITE_API_BASE_URL` mặc định là `http://localhost:8000/api/v1`. `AGENT_PROXY_TARGET` chỉ dùng cho Vite dev proxy: request `/agent/*` được chuyển tiếp tới agent và prefix `/agent` bị bỏ. Không đặt secret hoặc API key trong biến `VITE_*`, vì giá trị Vite được đưa vào bundle phía trình duyệt.

Khi chạy bằng Compose, `docker-compose.yml` đặt `VITE_API_BASE_URL` theo `API_PORT`; container frontend chạy `npm ci` lúc khởi động và do đó cần truy cập npm registry. Agent hiện bị comment trong Compose, vì vậy chat không hoạt động qua Compose cho tới khi service agent được bật và cấu hình.

## Các luồng chính

- **Khách:** trang chủ, danh sách/chi tiết sản phẩm, danh sách/chi tiết cửa hàng (`/shops`, `/shops/:shopId`), khuyến mãi và guest cart.
- **Customer:** đăng nhập/đăng ký qua backend (`AuthProvider`); xem tài khoản, địa chỉ, đơn hàng, wishlist, theo dõi shop, đánh giá, thông báo in-app, hộp thư với shop và các khu vực khác tùy API hỗ trợ.
- **Seller:** portal (`/seller`) và các luồng quản lý shop, sản phẩm, SKU/tồn kho, đơn hàng, đánh giá & phản hồi, hộp thư khách hàng và dashboard thống kê.
- **Admin:** portal quản trị (`/admin`) danh mục/thương hiệu, khách hàng, seller/product moderation, đơn hàng, recommendation (`/admin/recommendation`), thống kê AI Assistant (`/admin/ai-analytics`) và audit log.
- **Chat (`ChatWidget`):** gọi agent qua proxy dev `/agent` với SSE streaming (`/agent/api/v1/chat/messages/stream`, fallback JSON `/chat/messages`), tự động chuyển `mode: "seller"` trên các trang `/seller/*` và `mode: "customer"` ở các trang còn lại; hiển thị product cards, shop cards, bảng so sánh, bộ lọc đang áp dụng, câu hỏi làm rõ và lịch sử hội thoại. Yêu cầu bearer access token hợp lệ.

Danh sách route đầy đủ nằm trong [ROUTES.md](ROUTES.md). Việc một trang/component tồn tại không có nghĩa API nghiệp vụ tương ứng đã được backend triển khai; đối chiếu phạm vi trong [backend README](../ecom-backend/README.md).

## Dữ liệu và xác thực

- `MarketplaceProvider` tải category, brand, product và shop từ backend; lỗi tải hoặc catalog rỗng không được thay bằng bộ dữ liệu mock.
- `AuthProvider` gọi API xác thực FastAPI. JWT access token được giữ trong bộ nhớ, không ghi vào `localStorage`; khôi phục phiên dùng cơ chế refresh của backend.
- Giỏ guest được lưu trong `localStorage`; giỏ customer đã đăng nhập được đồng bộ qua API backend. Lựa chọn dòng hàng khi checkout có thể nằm trong `sessionStorage`.
- Một số vùng UI hiện vẫn chỉ là giao diện hoặc trạng thái client-side; không xem local state/audit UI là dữ liệu đã lưu bền vững trên server.
- Không có tài khoản demo mặc định được bảo đảm hoạt động. Tạo user/admin qua backend theo hướng dẫn service tương ứng.

## Giới hạn cần lưu ý

Frontend không tự cung cấp OAuth, xác minh email/OTP, cổng thanh toán, tích hợp vận chuyển, email/push notification hoặc persistence đa thiết bị cho dữ liệu chỉ lưu trong trình duyệt. Backend hiện hỗ trợ COD và một phần các luồng marketplace; xem backlog trong `ecom-backend/README.md` để biết phạm vi chưa triển khai. Không dùng các trang UI chưa nối API như chức năng nghiệp vụ thật.
