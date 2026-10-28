import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { useAuth } from "../providers/AuthProvider";
import { AuthLoadingScreen } from "./RequireAuth";

interface Props {
  children: ReactNode;
}

/**
 * RequireCustomerAuth – Cổng bảo vệ chỉ dành cho khách hàng:
 * - Bắt buộc phải xác thực (nếu chưa đăng nhập -> chuyển sang /auth/login).
 * - Không cho Admin hoặc Seller truy cập vào trang cá nhân của khách hàng:
 *   + Admin truy cập -> tự động chuyển hướng về /admin.
 *   + Seller truy cập -> tự động chuyển hướng về /seller.
 */
export function RequireCustomerAuth({ children }: Props) {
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

  // Phân quyền chặt chẽ: không để admin hay seller vào trang khách hàng
  if (isAdmin) {
    return <Navigate to="/admin" replace />;
  }

  if (isSeller) {
    return <Navigate to="/seller" replace />;
  }

  return <>{children}</>;
}
