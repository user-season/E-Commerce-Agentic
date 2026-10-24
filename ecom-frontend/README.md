# NAOH Shop — Frontend Marketplace Demo

React 19 · TypeScript · Vite 6 · React Router 7 · Lucide Icons · CSS responsive

Phiên bản này hợp nhất giao diện đã làm trước đây và bổ sung Customer, Seller, Admin. **Đây là frontend demo offline (client-side), không phải hệ thống thương mại điện tử có backend/bảo mật thật.**

## 1. Chạy dự án

Yêu cầu Node.js phiên bản tương thích với Vite (khuyến nghị Node.js 22 LTS trở lên):

```bash
npm install
npm run dev
```

Mở `http://localhost:5173` (hoặc URL Vite hiển thị).

```bash
npm run typecheck
npm run build
npm test
```

**Lưu ý:** Môi trường tạo mã nguồn không kết nối được npm registry (`EAI_AGAIN`), nên chưa thể chạy build Vite hoặc Vitest với gói npm thật ở đây. Đã kiểm tra cú pháp TS/TSX, đường dẫn import, kiểm tra kiểu bằng shim và kiểm tra tính toán catalog/checkout trong phiên làm việc.

## 2. Điều hướng nhanh

| Vai trò | Điểm bắt đầu | Ví dụ trang |
|---|---|---|
| Guest | `/` | `/products`, `/products/1`, `/cart`, `/shops/naoh-official`, `/promotions` |
| Customer | `/auth/login` → `/account` | `/account/addresses`, `/account/orders`, `/account/reviews`, `/account/wishlist`, `/account/messages` |
| Seller | `/seller` | `/seller/products`, `/seller/products/new`, `/seller/orders`, `/seller/vouchers`, `/seller/staff` |
| Admin | `/admin` | `/admin/seller-approvals`, `/admin/moderation`, `/admin/catalog`, `/admin/orders`, `/admin/audit` |

Danh sách đầy đủ ở [ROUTES.md](ROUTES.md).

**Đăng nhập thử (Customer):** `demo@naoh.shop` / `Naoh12345!`

Seller và Admin là **bản xem trước giao diện, không sử dụng bảo mật phân quyền**, ai chạy bản demo cũng mở được. Không đưa bản này trực tiếp lên internet với vai trò quản trị thật.

## 3. Thử quy trình mua hàng

1. `/products` → chọn sản phẩm → `/products/1` → chọn SKU, số lượng → **Thêm vào giỏ**.
2. `/cart` → chọn các SKU cần mua → **Thanh toán**.
3. Nếu chưa đăng nhập, giao diện đưa về `/auth/login`. Dùng tài khoản demo ở trên.
4. `/checkout` → chọn địa chỉ, phương thức giao hàng, COD → nhập `NAOH50` (nếu đủ giá trị) → tạo đơn demo.
5. Xem trang xác nhận và `/account/orders`. Tồn kho của SKU được giảm trong dữ liệu trình duyệt.
6. `/seller/orders` → xử lý đơn → `/account/orders/:id` → xác nhận nhận hàng, đánh giá, đổi trả.
7. Khi hủy đơn demo, tồn kho SKU được hoàn về trong trạng thái trình duyệt.

## 4. Thử Seller → Admin → Storefront

1. `/seller/products/new` → tạo sản phẩm, hai SKU (Tiêu chuẩn / Plus), đặt trạng thái **Gửi kiểm duyệt**.
2. `/admin/moderation` → lọc **Chờ duyệt** → nhấn **Duyệt**.
3. `/products` → sản phẩm xuất hiện từ cùng nguồn catalog quản lý trong `MarketplaceProvider`.
4. `/seller/products` → sửa giá/tồn kho, tạm ẩn hoặc lưu trữ. Những thay đổi có hiệu lực trong giao diện khách mua.
5. `/seller/register` → gửi hồ sơ gian hàng → `/admin/seller-approvals` để duyệt/từ chối.

## 5. Dữ liệu và cấu trúc

- `src/data/store.ts`: dữ liệu gốc sản phẩm, biến thể, giá, tồn kho, danh mục.
- `src/data/home.ts`: dữ liệu banner.
- `src/data/checkout.ts`: phương thức giao hàng, phương thức thanh toán và địa chỉ demo.
- `src/data/marketplace.ts`: dữ liệu khởi tạo cho Customer / Seller / Admin.
- `src/data/navigation.ts`: menu điều hướng các vai trò.
- `src/app/providers/MarketplaceProvider.tsx`: **nguồn runtime** để cập nhật sản phẩm, shop, review, voucher, địa chỉ, trạng thái, v.v., lưu localStorage.
- `src/app/providers/ShopProvider.tsx`: giỏ hàng theo Product + SKU, wishlist, đặt đơn và chọn SKU thanh toán.
- `src/app/providers/AuthProvider.tsx`: phiên đăng nhập **demo**, lưu sessionStorage, không lưu mật khẩu.
- `src/app/router.tsx`: toàn bộ route. `src/features/marketplace/components/WorkspaceLayout.tsx`: giao diện chung cho ba portal.

Một số ảnh được tham chiếu từ Unsplash và cần internet để tải.

## 6. Những gì chưa thể hoạt động thật chỉ bằng frontend

- Đăng nhập Google OAuth, xác thực email/OTP, đổi/khôi phục mật khẩu thực tế, xóa tài khoản trên server.
- Xác thực/phân quyền bảo mật RBAC của Seller/Admin.
- Database thực, đồng bộ đa thiết bị, upload hình ảnh/video lên server.
- Chuyển khoản, ví điện tử, cổng thanh toán, giao vận, email/push notification thật.
- Tồn kho nguyên tử, giao dịch đồng thời, xử lý tranh chấp, hoàn tiền thật.
- Audit, monitoring hạ tầng thật; nhật ký trong bản này chỉ ghi nhận các thao tác demo.

Các chức năng trên có UI/luồng minh họa và phải kết nối API FastAPI để dùng thực tế. **Không dùng dữ liệu cá nhân thật hoặc khóa API/bí mật trong bản demo này.**

## 7. Lưu ý về dữ liệu demo

`localStorage` giữ trạng thái dữ liệu khi chuyển trang và tải lại. Muốn reset, dùng DevTools → Application → Local Storage để xóa các khóa `naoh:*`, sau đó tải lại. Những đơn hàng được tạo chỉ tồn tại trên thiết bị/trình duyệt đó.
