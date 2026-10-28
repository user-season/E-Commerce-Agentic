import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { useAuth } from "../providers/AuthProvider";
import { AuthLoadingScreen } from "./RequireAuth";

interface Props {
  children: ReactNode;
}

/**
 * RequireAdminAuth – Cổng bảo vệ tối mật cho khu vực Quản trị viên (/admin/*):
 * - Bắt buộc phải xác thực với token hợp lệ.
 * - Tuyệt đối không cho Customer hoặc Seller truy cập trái phép vào trang Admin.
 * - Chỉ user có role "ADMIN" (được truy vấn trực tiếp từ database) mới được phép vào.
 */
export function RequireAdminAuth({ children }: Props) {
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

  // Khách hàng hoặc Người bán không được phép vào trang quản trị
  if (!isAdmin) {
    if (isSeller) {
      return <Navigate to="/seller" replace />;
    }
    return <Navigate to="/forbidden" replace />;
  }

  return <>{children}</>;
}
