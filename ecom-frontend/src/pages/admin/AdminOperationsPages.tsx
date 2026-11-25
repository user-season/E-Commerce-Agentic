import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Check, Copy, Download, Eye, RotateCcw, Search, X } from "lucide-react";
import { Link } from "react-router";
import {
  adminService,
  API_BASE_URL,
  type AdminOrderPage,
  type AuditLogPage,
  type AuditLogRead,
} from "../../lib/api";
import { vnd } from "../../data/store";
import { PageHeading, Pill } from "../../features/marketplace/components/WorkspaceLayout";
import "../../styles/admin-ai-analytics.css";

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

const AUDIT_PAGE_SIZE = 25;

function auditActionTone(action: string): "ok" | "error" | "warn" | "customer" | "neutral" {
  if (action.includes("approved") || action.includes("activated")) return "ok";
  if (action.includes("rejected") || action.includes("deleted") || action.includes("suspended")) return "error";
  if (action.includes("status_changed") || action.includes("moderated")) return "warn";
  if (action.includes("export")) return "customer";
  return "neutral";
}

function entityDetailRoute(entityType: string, entityId: string): string | null {
  switch (entityType) {
    case "user":
      return `/admin/customers/${entityId}`;
    case "shop":
      return `/admin/sellers/${entityId}`;
    case "product":
      return `/admin/moderation/${entityId}`;
    case "seller_application":
      return `/admin/seller-approvals/${entityId}`;
    default:
      return null;
  }
}

function summarizeAuditDetail(detail: Record<string, unknown>): string {
  const parts: string[] = [];
  if (typeof detail.before === "string" && typeof detail.after === "string") {
    parts.push(`${detail.before} → ${detail.after}`);
  } else if (typeof detail.decision === "string") {
    parts.push(`Quyết định: ${detail.decision}`);
  }
  if (typeof detail.reason === "string" && detail.reason.trim()) {
    parts.push(`Lý do: ${detail.reason.trim()}`);
  }
  if (typeof detail.exported_rows === "number") {
    parts.push(`Xuất ${detail.exported_rows} dòng`);
  }
  if (parts.length > 0) return parts.join(" · ");
  const keys = Object.keys(detail);
  return keys.length > 0 ? keys.join(", ") : "—";
}

function CopyableShortId({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);

  async function onCopy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1400);
    } catch {
      // Clipboard unavailable
    }
  }

  return (
    <span className="ai-copy-chip" title={value}>
      <span>{value.length > 14 ? `${value.slice(0, 8)}…${value.slice(-4)}` : value}</span>
      <button type="button" onClick={() => void onCopy()} aria-label={`Sao chép ${value}`}>
        {copied ? <Check size={12} /> : <Copy size={12} />}
      </button>
    </span>
  );
}

export function AdminAuditPage() {
  const [action, setAction] = useState("");
  const [entityType, setEntityType] = useState("");
  const [actorSearch, setActorSearch] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [appliedFilters, setAppliedFilters] = useState({
    action: "",
    entityType: "",
    actorSearch: "",
    dateFrom: "",
    dateTo: "",
  });

  const [page, setPage] = useState(1);
  const [data, setData] = useState<AuditLogPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const [selectedLog, setSelectedLog] = useState<AuditLogRead | null>(null);

  const loadLogs = useCallback(() => {
    setLoading(true);
    setError(null);
    adminService
      .listAuditLogs({
        page,
        page_size: AUDIT_PAGE_SIZE,
        action: appliedFilters.action || undefined,
        entity_type: appliedFilters.entityType || undefined,
        actor_search: appliedFilters.actorSearch || undefined,
        date_from: appliedFilters.dateFrom ? `${appliedFilters.dateFrom}T00:00:00Z` : undefined,
        date_to: appliedFilters.dateTo ? `${appliedFilters.dateTo}T23:59:59Z` : undefined,
      })
      .then((result) => setData(result))
      .catch(() => setError("Không thể tải nhật ký kiểm toán."))
      .finally(() => setLoading(false));
  }, [appliedFilters, page]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  function onSubmitFilters(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    setAppliedFilters({ action, entityType, actorSearch, dateFrom, dateTo });
  }

  function onResetFilters() {
    setAction("");
    setEntityType("");
    setActorSearch("");
    setDateFrom("");
    setDateTo("");
    setPage(1);
    setAppliedFilters({ action: "", entityType: "", actorSearch: "", dateFrom: "", dateTo: "" });
  }

  async function onExportCsv() {
    setExporting(true);
    try {
      const blob = await adminService.exportAuditLogsCsv({
        action: appliedFilters.action || undefined,
        entity_type: appliedFilters.entityType || undefined,
        actor_search: appliedFilters.actorSearch || undefined,
        date_from: appliedFilters.dateFrom ? `${appliedFilters.dateFrom}T00:00:00Z` : undefined,
        date_to: appliedFilters.dateTo ? `${appliedFilters.dateTo}T23:59:59Z` : undefined,
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `audit-logs-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      loadLogs();
    } catch {
      setError("Không thể xuất file CSV nhật ký kiểm toán.");
    } finally {
      setExporting(false);
    }
  }

  const pageCount = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="audit-admin-page">
      <PageHeading
        eyebrow="KIỂM TOÁN & TRUY VẾT"
        title="Nhật ký kiểm toán (Audit Logs)"
        description="Tra cứu, lọc và xuất báo cáo các thao tác quản trị quan trọng được ghi nhận trong PostgreSQL."
      />

      <form className="audit-filter-bar" onSubmit={onSubmitFilters}>
        <div className="audit-filter-grid">
          <div className="audit-filter-field">
            <label htmlFor="audit-action-filter">Hành động</label>
            <select
              id="audit-action-filter"
              className="ai-select"
              value={action}
              onChange={(e) => setAction(e.target.value)}
            >
              <option value="">Tất cả hành động</option>
              {(data?.available_actions ?? []).map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>

          <div className="audit-filter-field">
            <label htmlFor="audit-entity-filter">Loại đối tượng</label>
            <select
              id="audit-entity-filter"
              className="ai-select"
              value={entityType}
              onChange={(e) => setEntityType(e.target.value)}
            >
              <option value="">Tất cả đối tượng</option>
              {(data?.available_entity_types ?? []).map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>

          <div className="audit-filter-field">
            <label htmlFor="audit-search-filter">Quản trị viên / Mã đối tượng</label>
            <input
              id="audit-search-filter"
              className="ai-input"
              type="text"
              placeholder="Email, tên hoặc UUID..."
              value={actorSearch}
              onChange={(e) => setActorSearch(e.target.value)}
            />
          </div>

          <div className="audit-filter-field">
            <label htmlFor="audit-from-filter">Từ ngày</label>
            <input
              id="audit-from-filter"
              className="ai-input"
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
            />
          </div>

          <div className="audit-filter-field">
            <label htmlFor="audit-to-filter">Đến ngày</label>
            <input
              id="audit-to-filter"
              className="ai-input"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
            />
          </div>
        </div>

        <div className="audit-filter-actions">
          <div className="ai-toolbar-group">
            <button type="submit" className="ai-btn primary">
              <Search size={14} />
              Áp dụng lọc
            </button>
            <button type="button" className="ai-btn" onClick={onResetFilters}>
              <RotateCcw size={14} />
              Đặt lại
            </button>
          </div>
          <button
            type="button"
            className="ai-btn"
            onClick={() => void onExportCsv()}
            disabled={exporting}
          >
            <Download size={14} />
            {exporting ? "Đang xuất…" : "Xuất CSV"}
          </button>
        </div>
      </form>

      {loading ? (
        <div className="workspace-card"><p>Đang tải nhật ký kiểm toán...</p></div>
      ) : error ? (
        <div className="workspace-card">
          <p role="alert">{error}</p>
          <button type="button" className="ai-btn" onClick={loadLogs}>Thử lại</button>
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="workspace-card">
          <p>Không có bản ghi nhật ký kiểm toán nào phù hợp với bộ lọc.</p>
        </div>
      ) : (
        <>
          <div className="workspace-card table-scroll">
            <table className="workspace-table">
              <thead>
                <tr>
                  <th>Thời gian</th>
                  <th>Quản trị viên</th>
                  <th>Hành động</th>
                  <th>Đối tượng</th>
                  <th>Tóm tắt</th>
                  <th>Chi tiết</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((log) => {
                  const route = entityDetailRoute(log.entity_type, log.entity_id);
                  return (
                    <tr key={log.id}>
                      <td>
                        <small>{new Date(log.created_at).toLocaleString("vi-VN")}</small>
                      </td>
                      <td>
                        <div>
                          <strong>{log.actor_email || "Không rõ email"}</strong>
                        </div>
                        <CopyableShortId value={log.actor_id} />
                      </td>
                      <td>
                        <span className={`ai-badge ${auditActionTone(log.action)}`}>
                          {log.action}
                        </span>
                      </td>
                      <td>
                        <div>
                          <strong>{log.entity_type}</strong>
                        </div>
                        {route ? (
                          <Link to={route}>
                            <small>{log.entity_id.slice(0, 8)}…</small>
                          </Link>
                        ) : (
                          <CopyableShortId value={log.entity_id} />
                        )}
                      </td>
                      <td>
                        <div className="audit-summary-text" title={summarizeAuditDetail(log.detail)}>
                          {summarizeAuditDetail(log.detail)}
                        </div>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="ai-btn"
                          onClick={() => setSelectedLog(log)}
                        >
                          <Eye size={13} />
                          Xem
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="ai-pagination" aria-label="Phân trang nhật ký kiểm toán">
            <span>
              Trang {data.page} / {pageCount} · Tổng {data.total.toLocaleString("vi-VN")} bản ghi
            </span>
            <div className="ai-pagination-buttons">
              <button
                type="button"
                className="ai-btn"
                disabled={page <= 1}
                onClick={() => setPage((current) => current - 1)}
              >
                Trước
              </button>
              <button
                type="button"
                className="ai-btn"
                disabled={page >= pageCount}
                onClick={() => setPage((current) => current + 1)}
              >
                Tiếp
              </button>
            </div>
          </div>
        </>
      )}

      {selectedLog && (
        <div
          className="audit-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Chi tiết nhật ký kiểm toán"
          onClick={() => setSelectedLog(null)}
        >
          <div className="audit-modal" onClick={(e) => e.stopPropagation()}>
            <div className="audit-modal-head">
              <h3>Chi tiết bản ghi Audit</h3>
              <button
                type="button"
                className="ai-btn"
                onClick={() => setSelectedLog(null)}
                aria-label="Đóng"
              >
                <X size={14} />
              </button>
            </div>

            <div className="audit-diff-box">
              <div className="audit-diff-item">
                <strong>Hành động</strong>
                <span>{selectedLog.action}</span>
              </div>
              <div className="audit-diff-item">
                <strong>Thời gian</strong>
                <span>{new Date(selectedLog.created_at).toLocaleString("vi-VN")}</span>
              </div>
              <div className="audit-diff-item">
                <strong>Người thực hiện</strong>
                <span>
                  {selectedLog.actor_email || selectedLog.actor_id}
                  {selectedLog.actor_name ? ` (${selectedLog.actor_name})` : ""}
                </span>
              </div>
              <div className="audit-diff-item">
                <strong>Đối tượng</strong>
                <span>{selectedLog.entity_type} · {selectedLog.entity_id}</span>
              </div>
            </div>

            {(selectedLog.detail.before !== undefined || selectedLog.detail.after !== undefined) && (
              <div className="audit-diff-box">
                <div className="audit-diff-item">
                  <strong>Trước thay đổi (before)</strong>
                  <span>{String(selectedLog.detail.before ?? "—")}</span>
                </div>
                <div className="audit-diff-item">
                  <strong>Sau thay đổi (after)</strong>
                  <span>{String(selectedLog.detail.after ?? "—")}</span>
                </div>
              </div>
            )}

            {typeof selectedLog.detail.reason === "string" && selectedLog.detail.reason.trim() && (
              <div className="audit-diff-item">
                <strong>Lý do ghi nhận</strong>
                <span>{selectedLog.detail.reason}</span>
              </div>
            )}

            <div>
              <strong style={{ display: "block", fontSize: 12, marginBottom: 6, color: "#475569" }}>
                Dữ liệu chi tiết (JSON)
              </strong>
              <pre className="audit-json-pre">
                {JSON.stringify(selectedLog.detail, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
