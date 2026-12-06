# NAOH — Xác thực & Phân quyền Frontend

Xác thực trên `ecom-frontend` được kết nối trực tiếp với FastAPI backend (`ecom-backend/app/modules/auth/auth_router.py`), **không** dùng tài khoản demo hardcoded hay lưu mật khẩu trên trình duyệt.

## Các route xác thực hiện có

- `/auth/login` — Đăng nhập bằng email và mật khẩu qua `POST /api/v1/auth/login`.
- `/auth/register` — Đăng ký tài khoản mới qua `POST /api/v1/auth/register`.
- `/forbidden` — Trang thông báo không đủ quyền truy cập khi user đăng nhập nhưng thiếu vai trò phù hợp.
- `/account/security` — Đổi mật khẩu qua `POST /api/v1/auth/change-password` (sau khi đổi mật khẩu, cookie refresh bị xóa).

> Các route `/auth/forgot-password` và `/auth/verify-email` hiện **không** được khai báo trong `src/app/router.tsx`.

## Cơ chế phiên và bảo mật

- **Access token trong bộ nhớ:** JWT access token được giữ trong `src/lib/api/tokenStore.ts` (RAM), không ghi vào `localStorage` hay `sessionStorage`.
- **Refresh session qua `httpOnly` cookie:** Khi đăng nhập thành công, `ecom-backend` đặt cookie `refresh_token` (`HttpOnly`, `SameSite=Lax`). Khi tải lại trang hoặc access token hết hạn (`401`), `AuthProvider` / API client gọi `POST /api/v1/auth/refresh` (kèm `credentials: "include"`) để xoay vòng phiên và lấy access token mới.
- **Đăng xuất:** Gọi `POST /api/v1/auth/logout` để thu hồi refresh session trong database và xóa cookie, đồng thời xóa token trong bộ nhớ.
- **Phân quyền route:** Các guard `RequireCustomerAuth`, `RequireSellerAuth`, `RequireAdminAuth` kiểm tra trạng thái đăng nhập và mảng `roles` (`CUSTOMER`, `SELLER`, `ADMIN`) do backend trả về. Phân quyền dữ liệu cuối cùng luôn do backend kiểm soát trên từng API.
- **Tạo tài khoản Admin:** Không có tài khoản admin mặc định trong repo; tạo bằng lệnh `python -m scripts.create_admin` trong `ecom-backend` (hoặc `docker compose exec backend python -m scripts.create_admin`).

## Giới hạn hiện tại

- Chưa triển khai Google OAuth thật (nút đăng nhập Google chỉ là giao diện thông báo chưa hỗ trợ).
- Chưa có xác minh email qua mail thật, OTP điện thoại, quên/đặt lại mật khẩu hay 2FA.
