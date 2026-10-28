import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { useAuth } from "../providers/AuthProvider";

/**
 * Màn hình chờ khi đang xác thực phiên đăng nhập với backend qua token
 */
export function AuthLoadingScreen() {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        minHeight: "50vh",
        gap: 16,
        color: "#6b7280",
        fontSize: "13px",
      }}
    >
      <div
        style={{
          width: 32,
          height: 32,
          border: "3px solid #e5e7eb",
          borderTopColor: "#222426",
          borderRadius: "50%",
          animation: "spin 0.8s linear infinite",
        }}
      />
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      <span>Đang kiểm tra quyền truy cập...</span>
    </div>
  );
}

interface RequireAuthProps {
  children: ReactNode;
}

/**
 * RequireAuth – Bắt buộc người dùng phải xác thực.
 * Nếu chưa đăng nhập, chuyển hướng sang /auth/login kèm tham số `from` để quay lại.
 */
export function RequireAuth({ children }: RequireAuthProps) {
  const { isAuthenticated, status } = useAuth();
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

  return <>{children}</>;
}
