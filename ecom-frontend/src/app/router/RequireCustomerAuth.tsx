import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { useAuth } from "../providers/AuthProvider";
import { AuthLoadingScreen } from "./RequireAuth";

interface Props {
  children: ReactNode;
}

/**
 * RequireCustomerAuth – Cổng bảo vệ cho khu vực mua sắm cá nhân (/account/*, /checkout):
 * - Bắt buộc phải xác thực (nếu chưa đăng nhập -> chuyển sang /auth/login).
 * - Cho phép cả Khách hàng (CUSTOMER) và Người bán (SELLER) mua sắm, thanh toán và quản lý đơn mua như người dùng bình thường.
 * - Admin truy cập -> tự động chuyển hướng về /admin.
 */
export function RequireCustomerAuth({ children }: Props) {
  const { isAuthenticated, status, isAdmin } = useAuth();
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

  if (isAdmin) {
    return <Navigate to="/admin" replace />;
  }

  return <>{children}</>;
}
