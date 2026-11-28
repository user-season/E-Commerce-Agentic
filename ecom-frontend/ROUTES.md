# Danh sách route NAOH (`src/app/router.tsx`)

> Việc một route tồn tại trên UI không tự đồng nghĩa toàn bộ hành động trên trang đã có API backend; các trang đánh dấu *(UI preview / client-side)* chưa có đầy đủ persistence ở server.

## Public / Storefront (`StorefrontLayout`)

- `/`: Trang chủ (banner, danh mục, nổi bật, gợi ý sản phẩm).
- `/products`: Tìm kiếm, lọc (danh mục, thương hiệu, cửa hàng, giá, đánh giá, tồn kho), sắp xếp và phân trang từ backend.
- `/products/:productId`: Chi tiết sản phẩm, biến thể, giá, tồn kho, đánh giá, cửa hàng, sản phẩm liên quan/gợi ý và mua ngay (`DirectCheckoutModal`).
- `/shops`: Danh sách và tìm kiếm cửa hàng công khai.
- `/shops/:shopId`: Trang cửa hàng, sản phẩm của shop và theo dõi shop.
- `/promotions`, `/flash-sale`: Trang khuyến mãi *(UI preview)*.
- `/cart`: Giỏ hàng (guest lưu `localStorage`, customer đồng bộ backend).
- `/checkout`: Thanh toán COD (bảo vệ bởi `RequireCustomerAuth`, gọi báo giá và tạo đơn trên backend).
- `/orders/:orderId/success`: Xác nhận đặt hàng thành công.
- `/auth/login`, `/auth/register`: Đăng nhập và đăng ký qua backend.
- `/forbidden`: Thông báo không đủ quyền truy cập.

## Customer (`/account`, bảo vệ bởi `RequireCustomerAuth`)

- `/account`: Tổng quan tài khoản.
- `/account/profile`: Thông tin cá nhân.
- `/account/security`: Bảo mật tài khoản & đổi mật khẩu.
- `/account/addresses`: Quản lý sổ địa chỉ giao hàng.
- `/account/orders`, `/account/orders/:id`: Danh sách và chi tiết đơn hàng, hủy đơn/xác nhận đã nhận.
- `/account/reviews`: Đánh giá sản phẩm đã giao.
- `/account/wishlist`: Sản phẩm yêu thích.
- `/account/followed-shops`: Cửa hàng đang theo dõi.
- `/account/notifications`: Thông báo in-app.
- `/account/messages`: Hộp thư nhắn tin với cửa hàng.
- `/account/returns`, `/account/search-history`, `/account/vouchers`, `/account/loyalty`, `/account/delete`: Các màn hình mở rộng *(UI preview / client-side)*.

## Seller (`/seller`, bảo vệ bởi `RequireSellerAuth`)

- `/seller`: Tổng quan gian hàng và biểu đồ/KPI từ analytics backend.
- `/seller/register`: Nộp và theo dõi hồ sơ đăng ký gian hàng.
- `/seller/shop`: Cài đặt thông tin cửa hàng (gồm chế độ tạm nghỉ bán).
- `/seller/products`, `/seller/products/new`, `/seller/products/:id/edit`: Quản lý sản phẩm, biến thể SKU, ảnh, tồn kho và gửi duyệt.
- `/seller/orders`: Xử lý, chuyển trạng thái và hủy đơn thuộc shop.
- `/seller/reviews`: Xem và phản hồi đánh giá khách hàng.
- `/seller/messages`: Hộp thư trao đổi với khách hàng.
- `/seller/returns`, `/seller/vouchers`: Các màn hình mở rộng *(UI preview / client-side)*.

## Admin (`/admin`, bảo vệ bởi `RequireAdminAuth`, dùng `AdminLayout`)

- `/admin`: Dashboard tổng quan toàn sàn (kèm tóm tắt AI Assistant).
- `/admin/customers`, `/admin/customers/:id`: Danh sách, chi tiết và khóa/mở khóa tài khoản.
- `/admin/sellers`, `/admin/sellers/:id`: Danh sách, chi tiết và thay đổi trạng thái gian hàng.
- `/admin/seller-approvals`, `/admin/seller-approvals/:id`: Duyệt/từ chối hồ sơ đăng ký seller.
- `/admin/moderation`, `/admin/moderation/:id`: Kiểm duyệt sản phẩm chờ duyệt.
- `/admin/catalog`: Quản lý danh mục và thương hiệu.
- `/admin/orders`: Giám sát đơn hàng toàn sàn.
- `/admin/recommendation`: Quản lý vòng đời Recommendation MLOps (trích xuất dataset, training job, model registry, kích hoạt/rollback).
- `/admin/ai-analytics`: Thống kê vận hành AI Assistant (lượt chat, độ trễ, token, tỷ lệ lỗi).
- `/admin/audit`: Nhật ký quản trị có lọc và xuất CSV.
- `/admin/system`: Kiểm tra hệ thống *(một phần thông số mô phỏng phía client)*.
