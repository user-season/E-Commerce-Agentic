import { useEffect, useState } from "react";
import { adminService, API_BASE_URL, type AdminOrderPage, type AuditLogRead } from "../../lib/api";
import { vnd } from "../../data/store";
import { PageHeading, Pill } from "../../features/marketplace/components/WorkspaceLayout";

const ADMIN_ORDER_PAGE_SIZE = 30;

export function AdminOrdersPage() {
  const [orders, setOrders] = useState<AdminOrderPage | null>(null);
  const [page, setPage] = useState(1);
  const [retryCount, setRetryCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const pageCount = orders ? Math.max(1, Math.ceil(orders.total / orders.page_size)) : 1;

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    adminService.listOrders(page, ADMIN_ORDER_PAGE_SIZE)
      .then((data) => { if (active) setOrders(data); })
      .catch(() => { if (active) setError("Không thể tải danh sách đơn hàng."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [page, retryCount]);

  return (
    <>
      <PageHeading
        title="Giám sát đơn hàng"
        description="Theo dõi toàn bộ đơn hàng được ghi nhận trong cơ sở dữ liệu."
      />
      {loading ? (
        <div className="workspace-card"><p>Đang tải đơn hàng...</p></div>
      ) : error ? (
        <div className="workspace-card">
          <p role="alert">{error}</p>
          <button type="button" onClick={() => setRetryCount((count) => count + 1)}>Thử lại</button>
        </div>
      ) : !orders || orders.items.length === 0 ? (
        <div className="workspace-card"><p>Chưa có đơn hàng nào trong hệ thống.</p></div>
      ) : (
        <>
          <div className="workspace-card table-scroll">
            <table className="workspace-table">
              <thead>
                <tr>
                  <th>Mã đơn</th>
                  <th>Khách hàng</th>
                  <th>Trạng thái</th>
                  <th>Giá trị</th>
                  <th>Thời gian</th>
                </tr>
              </thead>
              <tbody>
                {orders.items.map((order) => (
                  <tr key={order.id}>
                    <td><strong>{order.order_number}</strong></td>
                    <td>{order.customer_email}</td>
                    <td>{order.status}</td>
                    <td>{vnd(order.total_amount)}</td>
                    <td><small>{new Date(order.created_at).toLocaleString("vi-VN")}</small></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="workspace-row" aria-label="Phân trang đơn hàng">
            <button type="button" disabled={page <= 1} onClick={() => setPage((current) => current - 1)}>Trước</button>
            <span>Trang {page} / {pageCount} · {orders.total} đơn hàng</span>
            <button type="button" disabled={page >= pageCount} onClick={() => setPage((current) => current + 1)}>Tiếp</button>
          </div>
        </>
      )}
    </>
  );
}

const SYSTEM_HEALTH_ENDPOINTS = [
  { label: "FastAPI Backend REST API", path: "/health" },
  { label: "PostgreSQL Database", path: "/ready" },
] as const;

type HealthState = "checking" | "active" | "unavailable";

export function AdminSystemPage() {
  const [health, setHealth] = useState<Record<string, HealthState>>({});

  useEffect(() => {
    let active = true;
    Promise.all(SYSTEM_HEALTH_ENDPOINTS.map(async ({ path }) => {
      try {
        const response = await fetch(`${API_BASE_URL.replace(/\/$/, "")}${path}`);
        const body = response.ok ? await response.json() as { status?: string } : null;
        return [path, body?.status === "ok" || body?.status === "ready" ? "active" : "unavailable"] as const;
      } catch {
        return [path, "unavailable"] as const;
      }
    })).then((results) => {
      if (active) setHealth(Object.fromEntries(results));
    });
    return () => { active = false; };
  }, []);

  return (
    <>
      <PageHeading
        title="Cấu hình hệ thống"
        description="Thông tin kết nối máy chủ và trạng thái API."
      />
      <div className="workspace-card">
        <h3>Tình trạng kết nối dịch vụ</h3>
        {SYSTEM_HEALTH_ENDPOINTS.map(({ label, path }) => (
          <div className="workspace-row" key={path}>
            <span>{label}</span>
            <Pill status={health[path] ?? "checking"} />
          </div>
        ))}
        <p className="muted" style={{ marginTop: 12 }}>
          Trạng thái xác thực JWT và RBAC không được endpoint health hiện tại kiểm tra riêng.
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
