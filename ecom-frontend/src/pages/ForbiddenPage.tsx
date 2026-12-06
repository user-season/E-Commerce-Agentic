import { ShieldAlert, Home, ArrowLeft } from "lucide-react";
import { Link, useNavigate } from "react-router";
import { useAuth } from "../app/providers/AuthProvider";

export default function ForbiddenPage() {
  const navigate = useNavigate();
  const { user, isAdmin, isSeller } = useAuth();

  const portalLink = isAdmin
    ? { to: "/admin", label: "Về trang Quản trị viên" }
    : isSeller
      ? { to: "/seller", label: "Về Seller Center" }
      : { to: "/account", label: "Về Tài khoản cá nhân" };

  return (
    <div className="not-found" style={{ minHeight: "65vh" }}>
      <div
        style={{
          width: 64,
          height: 64,
          borderRadius: "50%",
          background: "#fee2e2",
          color: "#dc2626",
          display: "grid",
          placeItems: "center",
          marginBottom: 16,
        }}
      >
        <ShieldAlert size={36} />
      </div>
      <h1 style={{ fontSize: "28px" }}>403 - Quyền truy cập bị từ chối</h1>
      <p style={{ maxWidth: "480px", color: "#6b7280", lineHeight: "1.6" }}>
        Bạn không có quyền truy cập vào khu vực này. Hệ thống NAOH bảo vệ nghiêm
        ngặt phân quyền người dùng giữa Khách hàng, Người bán và Quản trị viên.
      </p>
      {user && (
        <small style={{ color: "#9ca3af", marginBottom: "8px" }}>
          Tài khoản hiện tại: <strong>{user.email}</strong> (Vai trò:{" "}
          {user.roles.join(", ")})
        </small>
      )}
      <div style={{ display: "flex", gap: "12px", marginTop: "16px" }}>
        <button
          type="button"
          className="btn btn-dark"
          onClick={() => navigate(-1)}
          style={{ display: "inline-flex", alignItems: "center", gap: "8px" }}
        >
          <ArrowLeft size={16} /> Quay lại
        </button>
        <Link
          to={portalLink.to}
          className="btn btn-white"
          style={{ border: "1px solid #d1d5db" }}
        >
          {portalLink.label}
        </Link>
        <Link
          to="/"
          className="btn btn-white"
          style={{
            border: "1px solid #d1d5db",
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
          }}
        >
          <Home size={16} /> Về trang chủ
        </Link>
      </div>
    </div>
  );
}
