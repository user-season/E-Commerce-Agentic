import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { useAuth } from "../providers/AuthProvider";
import { AuthLoadingScreen } from "./RequireAuth";

interface Props {
  children: ReactNode;
}

/**
 * RequireSellerAuth – Cổng bảo vệ khu vực Seller Center (/seller/*):
 * - Bắt buộc phải đăng nhập.
 * - Không cho Admin can thiệp vào trang của Seller (Admin có khu vực /admin riêng).
 * - Nếu là khách hàng bình thường chưa có quyền Seller:
 *   + Được phép vào trang /seller/register để nộp hồ sơ xin mở gian hàng.
 *   + Nếu cố truy cập các trang quản trị seller khác -> chuyển hướng sang /seller/register.
 */
export function RequireSellerAuth({ children }: Props) {
  const { isAuthenticated, status, isAdmin, isSeller } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return <AuthLoadingScreen />;
  }

  if (!isAuthenticated) {
    return (
      <Navigate
        to="/auth/login"
        replace
        state={{ from: location.pathname + location.search }}
      />
    );
  }

  // Admin có khu vực riêng, không để admin truy cập trang của người dùng khác
  if (isAdmin) {
    return <Navigate to="/admin" replace />;
  }

  // Khách hàng chưa được duyệt làm Seller chỉ được vào trang đăng ký mở shop
  const isRegistrationRoute = location.pathname === "/seller/register";
  if (!isSeller && !isRegistrationRoute) {
    return <Navigate to="/seller/register" replace />;
  }

  return <>{children}</>;
}
