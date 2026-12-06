# NAOH Shop — Kiến trúc Frontend

## Phân lớp thư mục (`src/`)

- `app/`:
  - `router.tsx` và `router/`: cấu hình React Router 7 kèm các guard phân quyền `RequireCustomerAuth`, `RequireSellerAuth`, `RequireAdminAuth`.
  - `layouts/`: `StorefrontLayout` (chứa header, footer và `ChatWidget`).
  - `providers/`: `AuthProvider`, `MarketplaceProvider`, `ShopProvider`.
- `lib/api/`: HTTP client (`client.ts`, `tokenStore.ts`, `errors.ts`) và các service gọi `ecom-backend` (auth, catalog, cart, orders, reviews, sellers, admin, recommendation, notifications) cũng như `ecom-agent` (`services/chatService.ts`).
- `components/`: component dùng chung, bao gồm `components/chat/ChatWidget.tsx` (trợ lý mua sắm / trợ lý người bán).
- `features/`: module theo miền nghiệp vụ (`home`, `product-listing`, `product-detail`, `shop-search`, `cart`, `checkout`, `auth`, `reviews`, `notifications`, `marketplace`, `seller-dashboard`, `admin`).
- `pages/`: trang public, `pages/auth`, `pages/customer`, `pages/seller`, `pages/admin`.
- `data/`: kiểu dữ liệu, cấu hình điều hướng (`navigation.ts`) và cấu hình hiển thị phụ trợ.
- `styles/`: CSS cho storefront, workspace, admin detail và chat widget.

## Quản lý trạng thái & kết nối API

- **`AuthProvider` (`src/app/providers/AuthProvider.tsx`):** kết nối trực tiếp tới `ecom-backend` (`/api/v1/auth/*`). JWT access token chỉ giữ trong bộ nhớ (`tokenStore`), không lưu `localStorage`. Khi tải lại trang, app khôi phục phiên qua `httpOnly` cookie (`POST /auth/refresh`); đăng xuất thu hồi phiên phía server (`POST /auth/logout`). Phân quyền (`isCustomer`, `isSeller`, `isAdmin`) lấy từ `roles` backend trả về.
- **`MarketplaceProvider` (`src/app/providers/MarketplaceProvider.tsx`):** tải dữ liệu catalog thực từ `ecom-backend` (danh mục, thương hiệu, sản phẩm, cửa hàng). Khi lỗi mạng hoặc DB rỗng, không thay thế bằng mock catalog.
- **`ShopProvider` (`src/app/providers/ShopProvider.tsx`):** quản lý giỏ hàng — lưu cục bộ bằng `localStorage` cho khách (guest) và đồng bộ qua API `/api/v1/cart` cho khách hàng đã đăng nhập. Dòng hàng chọn khi checkout có thể giữ tạm trong `sessionStorage`.
- **Checkout & đơn hàng:** gọi báo giá (`POST /checkout/quote` hoặc `/checkout/direct/quote`) và đặt hàng COD (`POST /checkout`, `/checkout/direct`) kèm `quote_token` và `idempotency_key`; giá và tồn kho do backend kiểm chứng trong giao dịch database.
- **AI Assistant (`ChatWidget.tsx` + `chatService.ts`):** gọi `ecom-agent` qua Vite proxy `/agent/api/v1/*`:
  - Tự động chọn `mode: "seller"` khi route bắt đầu bằng `/seller`, và `mode: "customer"` ở các route còn lại.
  - Gửi tin nhắn qua SSE streaming (`POST /chat/messages/stream`) để hiển thị tiến trình (`status`), văn bản tăng dần (`delta`), rồi render dữ liệu có cấu trúc (`products`, `shops`, `comparison`, `applied_filters`, `clarification`) từ sự kiện `done`.
  - Hỗ trợ xem và xóa lịch sử hội thoại (`/chat/conversations`), tự động refresh access token một lần khi gặp HTTP `401`.

## Phạm vi client-side còn lại

Một số màn hình phụ (ví dụ đổi trả, voucher, điểm thưởng, lịch sử tìm kiếm, trang xóa tài khoản, phần mô phỏng cấu hình hệ thống) hiện vẫn dùng trạng thái phía client hoặc ở mức giao diện preview vì backend chưa có module nghiệp vụ tương ứng. Đối chiếu danh sách API thực tế tại [ecom-backend/README.md](../ecom-backend/README.md).
