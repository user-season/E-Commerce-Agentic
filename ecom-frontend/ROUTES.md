# Danh sách route NAOH (`src/app/router.tsx`)

Toàn bộ các route hiện tại đều đã kết nối dữ liệu và thao tác thực tế với backend API.

## Public / Storefront (`StorefrontLayout`)

- `/`: Trang chủ (banner, danh mục, nổi bật, gợi ý sản phẩm).
- `/products`: Tìm kiếm, lọc (danh mục, thương hiệu, cửa hàng, giá, đánh giá, tồn kho), sắp xếp và phân trang từ backend.
- `/products/:productId`: Chi tiết sản phẩm, biến thể, giá, tồn kho, đánh giá, cửa hàng (kèm theo dõi shop lưu DB), sản phẩm liên quan/gợi ý và mua ngay (`DirectCheckoutModal`).
- `/shops`: Danh sách và tìm kiếm cửa hàng công khai.
- `/shops/:shopId`: Trang cửa hàng, sản phẩm của shop và theo dõi shop (đồng bộ backend `/users/me/followed-shops`).
- `/cart`: Giỏ hàng (guest lưu `localStorage`, customer đồng bộ backend).
- `/checkout`: Thanh toán COD (bảo vệ bởi `RequireCustomerAuth`, gọi báo giá và tạo đơn trên backend).
- `/orders/:orderId/success`: Xác nhận đặt hàng thành công.
- `/auth/login`, `/auth/register`: Đăng nhập và đăng ký bằng email/mật khẩu hoặc Google OAuth (`POST /auth/google`).
- `/forbidden`: Thông báo không đủ quyền truy cập.

## Customer (`/account`, bảo vệ bởi `RequireCustomerAuth`)

- `/account`: Tổng quan tài khoản (đơn hàng, yêu thích, cửa hàng đang theo dõi, địa chỉ từ backend).
- `/account/profile`: Xem và cập nhật thông tin cá nhân (`PATCH /users/me`).
- `/account/security`: Bảo mật tài khoản & đổi mật khẩu (`POST /auth/change-password`).
- `/account/addresses`: Quản lý sổ địa chỉ giao hàng.
- `/account/orders`, `/account/orders/:id`: Danh sách và chi tiết đơn hàng, hủy đơn/xác nhận đã nhận.
- `/account/reviews`: Đánh giá sản phẩm đã giao.
- `/account/wishlist`: Sản phẩm yêu thích.
- `/account/followed-shops`: Cửa hàng đang theo dõi (đồng bộ `/users/me/followed-shops`).
- `/account/notifications`: Thông báo in-app.
- `/account/messages`: Hộp thư nhắn tin với cửa hàng.
- `/account/delete`: Xóa tài khoản vĩnh viễn (`POST /users/me/delete`, ẩn danh PII & thu hồi phiên) và đăng xuất.

## Seller (`/seller`, bảo vệ bởi `RequireSellerAuth`)

- `/seller`: Tổng quan gian hàng và biểu đồ/KPI từ analytics backend.
- `/seller/register`: Nộp và theo dõi hồ sơ đăng ký gian hàng.
- `/seller/shop`: Cài đặt thông tin cửa hàng (gồm chế độ tạm nghỉ bán).
- `/seller/products`, `/seller/products/new`, `/seller/products/:id/edit`: Quản lý sản phẩm, biến thể SKU (tạo/sửa giá & thuộc tính), ảnh (thêm/xóa), tồn kho và gửi duyệt. Khi sửa sản phẩm đã duyệt (`approved`), hệ thống tự chuyển về `pending` để Admin kiểm duyệt lại.
- `/seller/orders`: Xử lý, chuyển trạng thái và hủy đơn thuộc shop.
- `/seller/reviews`: Xem và phản hồi đánh giá khách hàng.
- `/seller/messages`: Hộp thư trao đổi với khách hàng.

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
- `/admin/system`: Kiểm tra sức khỏe toàn bộ dịch vụ lõi (Backend, PostgreSQL, AI Agent, Recommendation API, MinIO, Recommendation PostgreSQL và Recommendation Worker heartbeat).
