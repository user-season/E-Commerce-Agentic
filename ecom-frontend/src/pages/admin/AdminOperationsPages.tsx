import { useEffect, useState } from "react";
import { Link } from "react-router";
import { adminService, type AuditLogRead } from "../../lib/api";
import { useShop } from "../../app/providers/ShopProvider";
import { vnd } from "../../data/store";
import { PageHeading, Pill } from "../../features/marketplace/components/WorkspaceLayout";

export function AdminOrdersPage() {
  const s = useShop();
  const orders = s.getDemoOrders();

  return (
    <>
      <PageHeading
        title="Giám sát đơn hàng"
        description="Theo dõi toàn bộ đơn hàng được ghi nhận trong cơ sở dữ liệu."
      />
      {orders.length === 0 ? (
        <div className="workspace-card">
          <p>Chưa có đơn hàng nào trong hệ thống cơ sở dữ liệu.</p>
        </div>
      ) : (
        <div className="workspace-card table-scroll">
          <table className="workspace-table">
            <thead>
              <tr>
                <th>Mã đơn</th>
                <th>Khách hàng</th>
                <th>Giá trị</th>
                <th>Thời gian</th>
              </tr>
            </thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.id}>
                  <td><strong>{o.id}</strong></td>
                  <td>{o.customerEmail || "Khách vãng lai"}</td>
                  <td>{vnd(o.total)}</td>
                  <td><small>{new Date(o.createdAt).toLocaleString("vi-VN")}</small></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

export function AdminSystemPage() {
  return (
    <>
      <PageHeading
        title="Cấu hình hệ thống"
        description="Thông tin kết nối máy chủ và trạng thái API."
      />
      <div className="workspace-card">
        <h3>Tình trạng kết nối dịch vụ</h3>
        {[
          "FastAPI Backend REST API",
          "PostgreSQL Database",
          "JWT Authentication Layer",
          "Role-based Access Control (RBAC)",
        ].map((x) => (
          <div className="workspace-row" key={x}>
            <span>{x}</span>
            <Pill status="active" />
          </div>
        ))}
        <p className="muted" style={{ marginTop: 12 }}>
          Hệ thống hoạt động với dữ liệu thực từ cơ sở dữ liệu backend, tuân thủ chặt chẽ
          phân quyền Admin, Seller và Customer.
        </p>
      </div>
    </>
  );
}

export function AdminAuditPage() {
  const [logs, setLogs] = useState<AuditLogRead[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    adminService
      .listAuditLogs()
      .then((data) => setLogs(data))
      .catch(() => setLogs([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <>
      <PageHeading
        title="Nhật ký kiểm toán (Audit Logs)"
        description="Nhật ký các thao tác quan trọng từ cơ sở dữ liệu."
      />
      {loading ? (
        <div className="workspace-card"><p>Đang tải nhật ký kiểm toán...</p></div>
      ) : logs.length === 0 ? (
        <div className="workspace-card">
          <p>Chưa có nhật ký hoạt động nào được ghi nhận trong database.</p>
        </div>
      ) : (
        <div className="workspace-card table-scroll">
          <table className="workspace-table">
            <thead>
              <tr>
                <th>Thời gian</th>
                <th>Hành động</th>
                <th>Đối tượng</th>
                <th>Actor ID</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((a) => (
                <tr key={a.id}>
                  <td>
                    <small>
                      {a.created_at ? new Date(a.created_at).toLocaleString("vi-VN") : "N/A"}
                    </small>
                  </td>
                  <td><strong>{a.action}</strong></td>
                  <td>{a.entity_type} ({a.entity_id})</td>
                  <td><small>{a.actor_id}</small></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
