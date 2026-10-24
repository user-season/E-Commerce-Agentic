# NAOH Shop frontend architecture

## Phân lớp

- `app/`: route, providers, layout.
- `data/`: nguồn dữ liệu mẫu và cấu hình chung.
- `components/`: component dùng chung giữa màn hình storefront.
- `features/home`, `features/product-listing`, `features/product-detail`, `features/cart`, `features/checkout`, `features/auth`: module giao diện và nghiệp vụ có sẵn từ các bước trước.
- `features/marketplace`: component dùng chung giữa Customer / Seller / Admin, thao tác trạng thái đơn.
- `pages/customer`, `pages/seller`, `pages/admin`: các trang theo vai trò.
- `styles/workspace.css`: giao diện responsive của ba workspace.

## State

`MarketplaceProvider` bao phủ `ShopProvider` nhằm thống nhất runtime catalog. Source gốc lấy từ `src/data/store.ts` và `src/data/marketplace.ts`; phiên làm việc cập nhật các bản sao được lưu trong localStorage. `ShopProvider` đọc SKU hiện hành từ MarketplaceProvider, không tạo bản sao danh mục riêng. Vì vậy Seller/Admin thay đổi catalog sẽ phản ánh ở các trang công khai.

Checkout lấy các địa chỉ và voucher từ MarketplaceProvider, còn vận chuyển/thanh toán demo từ `/data/checkout.ts`. Cart và Checkout lưu dòng theo khóa `productId::variantId`. Đơn đặt được snapshot dữ liệu SKU tại thời điểm demo checkout. Khi hủy đơn, thao tác UI hoàn lại tồn kho bằng `useOrderTransition`.

Những state demo này **không phải** cơ chế giao dịch an toàn hoặc phân quyền server. Backend tương lai phải kiểm tra giá và tồn kho trong một giao dịch database, thực hiện auth/authorization ở server và xử lý callback thanh toán idempotent.

## Kết nối FastAPI trong tương lai

1. Thay initial+localStorage trong `MarketplaceProvider` bằng API client/query hooks.
2. Tách AuthProvider thành session provider (cookie httpOnly) với access policy thực trên backend.
3. Tách modules sang `src/features/{feature}/api/` và `hooks/` sử dụng TanStack Query nếu ứng dụng mở rộng.
4. Thay local order creation bằng endpoint POST /orders/checkout với idempotency key và stock reservation.
5. Phân quyền theo resource + permission cho Seller/Admin; tạo audit server.
6. Dùng object storage có presigned URL cho hình ảnh/video, không upload vào localStorage.
