# Danh sách route NAOH

## Public / Guest
- `/`: Trang chủ; banner, danh mục, flash sale, nổi bật, newsletter demo.
- `/products`: tìm kiếm, bộ lọc danh mục/thương hiệu/cửa hàng/giá/rating/tồn kho, sắp xếp, phân trang.
- `/products/:productId`: gallery, video tùy chọn, biến thể, giá, tồn, đánh giá, cửa hàng, sản phẩm liên quan.
- `/shops/:shopId`: thông tin shop, chính sách, theo dõi, sản phẩm.
- `/promotions` và `/flash-sale`: khuyến mãi, voucher và sản phẩm giảm giá.
- `/cart`: chọn SKU, cập nhật số lượng, xóa, tính tổng.
- `/checkout`: bắt buộc đăng nhập demo; COD và voucher đủ điều kiện.
- `/orders/:orderId/success`: xác nhận đơn demo.
- `/auth/login`, `/auth/register`, `/auth/forgot-password`, `/auth/verify-email`.

## Customer (`/account`, cần phiên đăng nhập demo)
- `/account`: tổng quan.
- `/account/profile`, `/account/security`, `/account/addresses`.
- `/account/orders`, `/account/orders/:id`, `/account/returns`.
- `/account/reviews`, `/account/wishlist`, `/account/followed-shops`.
- `/account/search-history`, `/account/vouchers`, `/account/loyalty`.
- `/account/notifications`, `/account/messages`, `/account/delete`.

## Seller (`/seller`, preview)
- `/seller`: dashboard và thống kê.
- `/seller/register`: nộp hồ sơ.
- `/seller/shop`: thông tin, địa chỉ, chính sách.
- `/seller/staff`: mời/đổi vai trò nhân viên.
- `/seller/products`, `/seller/products/new`, `/seller/products/:id/edit`.
- `/seller/orders`, `/seller/returns`, `/seller/vouchers`.
- `/seller/reviews`, `/seller/messages`.

## Admin (`/admin`, preview)
- `/admin`: dashboard toàn sàn.
- `/admin/customers`: tra cứu, khóa/mở khóa demo.
- `/admin/sellers`, `/admin/seller-approvals`.
- `/admin/moderation`: kiểm duyệt sản phẩm.
- `/admin/catalog`: danh mục, thương hiệu.
- `/admin/orders`: giám sát/trạng thái đơn.
- `/admin/reviews`: kiểm duyệt đánh giá.
- `/admin/system`: bảng cấu hình thông báo và tình trạng mô phỏng.
- `/admin/audit`: audit logs local demo.
