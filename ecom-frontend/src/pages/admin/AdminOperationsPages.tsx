import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Activity,
  AlertTriangle,
  Check,
  Copy,
  Database,
  Download,
  Eye,
  RefreshCw,
  RotateCcw,
  ScrollText,
  Search,
  Server,
  ShieldAlert,
  ShoppingBag,
  X,
} from "lucide-react";
import { Link } from "react-router";
import {
  adminService,
  API_BASE_URL,
  type AdminOrderPage,
  type AuditLogPage,
  type AuditLogRead,
} from "../../lib/api";
import { vnd } from "../../data/store";
import {
  AdminEmptyState,
  AdminPageHeader,
  AdminStatusBadge,
} from "../../features/admin/components/AdminUi";
import { toast } from "../../lib/toast";
import "../../styles/admin-ai-analytics.css";

const ADMIN_ORDER_PAGE_SIZE = 30;

export function AdminOrdersPage() {
  const [orders, setOrders] = useState<AdminOrderPage | null>(null);
  const [page, setPage] = useState(1);
  const [retryCount, setRetryCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const pageCount = orders
    ? Math.max(1, Math.ceil(orders.total / orders.page_size))
    : 1;

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    adminService
      .listOrders(page, ADMIN_ORDER_PAGE_SIZE)
      .then((data) => {
        if (active) setOrders(data);
      })
      .catch(() => {
        if (active) {
          const message = "Không thể tải danh sách đơn hàng.";
          setError(message);
          toast.error(message, { id: "admin-orders-load-error" });
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, retryCount]);

  const pageRevenue =
    orders?.items.reduce((sum, item) => sum + Number(item.total_amount || 0), 0) ?? 0;

  return (
    <div className="adm-page">
      <AdminPageHeader
        eyebrow="VẬN HÀNH GIAO DỊCH"
        title="Giám sát đơn hàng"
        count={orders?.total}
        description="Theo dõi toàn bộ đơn hàng được ghi nhận trên sàn NAOH theo thời gian thực."
        actions={
          <button
            type="button"
            className="adm-btn"
            onClick={() => setRetryCount((c) => c + 1)}
            disabled={loading}
          >
            <RefreshCw size={14} className={loading ? "rec-spin" : ""} />
            Làm mới
          </button>
        }
      />

      {orders && orders.items.length > 0 && (
        <div className="adm-summary-strip">
          <span className="adm-summary-pill">
            Tổng đơn hàng <strong>{orders.total.toLocaleString("vi-VN")}</strong>
          </span>
          <span className="adm-summary-pill">
            Hiển thị trang {page} <strong>{orders.items.length} đơn</strong>
          </span>
          <span className="adm-summary-pill">
            Giá trị trang hiện tại <strong>{vnd(pageRevenue)}</strong>
          </span>
        </div>
      )}

      {loading ? (
        <div className="adm-card adm-card-pad" role="status">
          <p className="adm-subtitle" style={{ margin: 0 }}>
            Đang tải danh sách đơn hàng...
          </p>
        </div>
      ) : error ? (
        <div className="adm-alert error" role="alert">
          <span className="adm-alert-main">
            <AlertTriangle size={16} />
            <span>{error}</span>
          </span>
          <button
            type="button"
            className="adm-btn adm-btn-sm"
            onClick={() => setRetryCount((count) => count + 1)}
          >
            Thử lại
          </button>
        </div>
      ) : !orders || orders.items.length === 0 ? (
        <AdminEmptyState
          icon={<ShoppingBag size={22} />}
          title="Chưa có đơn hàng nào"
          description="Chưa có đơn hàng nào được ghi nhận trong hệ thống."
        />
      ) : (
        <>
          <section className="adm-card">
            <div className="adm-table-wrap">
              <table className="adm-table">
                <thead>
                  <tr>
                    <th>Mã đơn</th>
                    <th>Khách hàng</th>
                    <th>Trạng thái</th>
                    <th className="num">Giá trị</th>
                    <th>Thời gian tạo</th>
                  </tr>
                </thead>
                <tbody>
                  {orders.items.map((order) => (
                    <tr key={order.id}>
                      <td>
                        <code className="adm-mono">{order.order_number}</code>
                      </td>
                      <td>
                        <strong>{order.customer_email}</strong>
                      </td>
                      <td>
                        <AdminStatusBadge status={order.status} />
                      </td>
                      <td className="num">
                        <span className="adm-money">{vnd(order.total_amount)}</span>
                      </td>
                      <td>
                        <small style={{ color: "#64748b" }}>
                          {new Date(order.created_at).toLocaleString("vi-VN")}
                        </small>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <div className="adm-pagination" aria-label="Phân trang đơn hàng">
            <span>
              Trang <strong>{page}</strong> / {pageCount} · Tổng{" "}
              <strong>{orders.total.toLocaleString("vi-VN")}</strong> đơn hàng
            </span>
            <div className="adm-pagination-btns">
              <button
                type="button"
                className="adm-btn adm-btn-sm"
                disabled={page <= 1}
                onClick={() => setPage((current) => current - 1)}
              >
                Trước
              </button>
              <button
                type="button"
                className="adm-btn adm-btn-sm"
                disabled={page >= pageCount}
                onClick={() => setPage((current) => current + 1)}
              >
                Tiếp
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

const SYSTEM_HEALTH_ENDPOINTS = [
  {
    label: "FastAPI Backend REST API",
    description: "Cổng dịch vụ nghiệp vụ thương mại điện tử và xác thực.",
    path: "/health",
    icon: Server,
  },
  {
    label: "PostgreSQL Database",
    description: "Kết nối lưu trữ chính (readiness check qua backend).",
    path: "/ready",
    icon: Database,
  },
] as const;

type HealthState = "checking" | "active" | "unavailable";

interface HealthProbe {
  state: HealthState;
  latencyMs: number | null;
}

export function AdminSystemPage() {
  const [probes, setProbes] = useState<Record<string, HealthProbe>>({});
  const [checking, setChecking] = useState(false);

  const runHealthCheck = useCallback(() => {
    let active = true;
    setChecking(true);
    setProbes(
      Object.fromEntries(
        SYSTEM_HEALTH_ENDPOINTS.map(({ path }) => [
          path,
          { state: "checking" as HealthState, latencyMs: null },
        ]),
      ),
    );
    Promise.all(
      SYSTEM_HEALTH_ENDPOINTS.map(async ({ path }) => {
        const startedAt = performance.now();
        try {
          const response = await fetch(
            `${API_BASE_URL.replace(/\/$/, "")}${path}`,
          );
          const body = response.ok
            ? ((await response.json()) as { status?: string })
            : null;
          const elapsed = Math.round(performance.now() - startedAt);
          const ok = body?.status === "ok" || body?.status === "ready";
          return [
            path,
            {
              state: ok ? ("active" as HealthState) : ("unavailable" as HealthState),
              latencyMs: elapsed,
            },
          ] as const;
        } catch {
          return [
            path,
            { state: "unavailable" as HealthState, latencyMs: null },
          ] as const;
        }
      }),
    )
      .then((results) => {
        if (active) setProbes(Object.fromEntries(results));
      })
      .finally(() => {
        if (active) setChecking(false);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    return runHealthCheck();
  }, [runHealthCheck]);

  return (
    <div className="adm-page">
      <AdminPageHeader
        eyebrow="HẠ TẦNG & KẾT NỐI"
        title="Kiểm tra hệ thống"
        description="Giám sát tình trạng hoạt động và độ trễ phản hồi của các dịch vụ lõi."
        actions={
          <button
            type="button"
            className="adm-btn"
            onClick={() => runHealthCheck()}
            disabled={checking}
          >
            <RefreshCw size={14} className={checking ? "rec-spin" : ""} />
            {checking ? "Đang kiểm tra…" : "Kiểm tra lại"}
          </button>
        }
      />

      <div className="adm-health-grid">
        {SYSTEM_HEALTH_ENDPOINTS.map(({ label, description, path, icon: Icon }) => {
          const probe = probes[path] ?? { state: "checking", latencyMs: null };
          return (
            <section className="adm-health-card" key={path}>
              <div className="adm-health-head">
                <div style={{ display: "flex", gap: 12, alignItems: "flex-start" }}>
                  <span className="adm-kpi-icon">
                    <Icon size={17} />
                  </span>
                  <div>
                    <h3>{label}</h3>
                    <p className="adm-subtitle" style={{ marginTop: 4 }}>
                      {description}
                    </p>
                  </div>
                </div>
                <AdminStatusBadge status={probe.state} />
              </div>

              <div className="adm-health-meta">
                <code className="adm-mono">GET {path}</code>
                <span>
                  <Activity size={13} style={{ verticalAlign: "-2px", marginRight: 5 }} />
                  {probe.latencyMs !== null ? `${probe.latencyMs} ms` : "—"}
                </span>
              </div>
            </section>
          );
        })}
      </div>

      <div className="adm-alert info" role="note">
        <span className="adm-alert-main">
          <ShieldAlert size={17} />
          <span>
            API Base URL hiện tại: <code className="adm-mono">{API_BASE_URL}</code>. Trạng thái
            xác thực JWT và RBAC không được endpoint health hiện tại kiểm tra riêng.
          </span>
        </span>
      </div>
    </div>
  );
}

const AUDIT_PAGE_SIZE = 25;

function auditActionTone(
  action: string,
): "ok" | "error" | "warn" | "customer" | "neutral" {
  if (action.includes("approved") || action.includes("activated")) return "ok";
  if (
    action.includes("rejected") ||
    action.includes("deleted") ||
    action.includes("suspended")
  )
    return "error";
  if (action.includes("status_changed") || action.includes("moderated"))
    return "warn";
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
      toast.success("Đã sao chép mã.");
      window.setTimeout(() => setCopied(false), 1400);
    } catch {
      toast.error("Không thể sao chép vào bộ nhớ tạm.");
    }
  }

  return (
    <span className="ai-copy-chip" title={value}>
      <span>
        {value.length > 14 ? `${value.slice(0, 8)}…${value.slice(-4)}` : value}
      </span>
      <button
        type="button"
        onClick={() => void onCopy()}
        aria-label={`Sao chép ${value}`}
      >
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
        date_from: appliedFilters.dateFrom
          ? `${appliedFilters.dateFrom}T00:00:00Z`
          : undefined,
        date_to: appliedFilters.dateTo
          ? `${appliedFilters.dateTo}T23:59:59Z`
          : undefined,
      })
      .then((result) => setData(result))
      .catch(() => {
        const message = "Không thể tải nhật ký kiểm toán.";
        setError(message);
        toast.error(message, { id: "admin-audit-load-error" });
      })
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
    setAppliedFilters({
      action: "",
      entityType: "",
      actorSearch: "",
      dateFrom: "",
      dateTo: "",
    });
  }

  async function onExportCsv() {
    setExporting(true);
    try {
      const blob = await adminService.exportAuditLogsCsv({
        action: appliedFilters.action || undefined,
        entity_type: appliedFilters.entityType || undefined,
        actor_search: appliedFilters.actorSearch || undefined,
        date_from: appliedFilters.dateFrom
          ? `${appliedFilters.dateFrom}T00:00:00Z`
          : undefined,
        date_to: appliedFilters.dateTo
          ? `${appliedFilters.dateTo}T23:59:59Z`
          : undefined,
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `audit-logs-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      toast.success("Đã xuất file CSV nhật ký kiểm toán.");
      loadLogs();
    } catch {
      toast.error("Không thể xuất file CSV nhật ký kiểm toán.");
    } finally {
      setExporting(false);
    }
  }

  const pageCount = data
    ? Math.max(1, Math.ceil(data.total / data.page_size))
    : 1;

  return (
    <div className="adm-page audit-admin-page">
      <AdminPageHeader
        eyebrow="KIỂM TOÁN & TRUY VẾT"
        title="Nhật ký kiểm toán (Audit Logs)"
        count={data?.total}
        description="Tra cứu, lọc và xuất báo cáo các thao tác quản trị quan trọng được ghi nhận trong PostgreSQL."
        actions={
          <button
            type="button"
            className="adm-btn"
            onClick={() => void onExportCsv()}
            disabled={exporting}
          >
            <Download size={14} />
            {exporting ? "Đang xuất…" : "Xuất CSV"}
          </button>
        }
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
            <label htmlFor="audit-search-filter">
              Quản trị viên / Mã đối tượng
            </label>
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
            <button type="submit" className="adm-btn adm-btn-sm adm-btn-primary">
              <Search size={14} />
              Áp dụng lọc
            </button>
            <button
              type="button"
              className="adm-btn adm-btn-sm"
              onClick={onResetFilters}
            >
              <RotateCcw size={14} />
              Đặt lại
            </button>
          </div>
        </div>
      </form>

      {loading ? (
        <div className="adm-card adm-card-pad" role="status">
          <p className="adm-subtitle" style={{ margin: 0 }}>
            Đang tải nhật ký kiểm toán...
          </p>
        </div>
      ) : error ? (
        <div className="adm-alert error" role="alert">
          <span className="adm-alert-main">
            <AlertTriangle size={16} />
            <span>{error}</span>
          </span>
          <button type="button" className="adm-btn adm-btn-sm" onClick={loadLogs}>
            Thử lại
          </button>
        </div>
      ) : !data || data.items.length === 0 ? (
        <AdminEmptyState
          icon={<ScrollText size={22} />}
          title="Không có bản ghi phù hợp"
          description="Không có bản ghi nhật ký kiểm toán nào phù hợp với bộ lọc hiện tại."
        />
      ) : (
        <>
          <section className="adm-card">
            <div className="adm-table-wrap">
              <table className="adm-table">
                <thead>
                  <tr>
                    <th>Thời gian</th>
                    <th>Quản trị viên</th>
                    <th>Hành động</th>
                    <th>Đối tượng</th>
                    <th>Tóm tắt</th>
                    <th className="actions-col">Chi tiết</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((log) => {
                    const route = entityDetailRoute(log.entity_type, log.entity_id);
                    return (
                      <tr key={log.id}>
                        <td>
                          <small style={{ color: "#64748b" }}>
                            {new Date(log.created_at).toLocaleString("vi-VN")}
                          </small>
                        </td>
                        <td>
                          <div style={{ marginBottom: 4 }}>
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
                          <div style={{ marginBottom: 4 }}>
                            <strong>{log.entity_type}</strong>
                          </div>
                          {route ? (
                            <Link
                              to={route}
                              style={{ color: "#1e3a5f", fontWeight: 700, fontSize: 12 }}
                            >
                              {log.entity_id.slice(0, 8)}…
                            </Link>
                          ) : (
                            <CopyableShortId value={log.entity_id} />
                          )}
                        </td>
                        <td>
                          <div
                            className="audit-summary-text"
                            title={summarizeAuditDetail(log.detail)}
                          >
                            {summarizeAuditDetail(log.detail)}
                          </div>
                        </td>
                        <td className="actions-col">
                          <button
                            type="button"
                            className="adm-btn adm-btn-sm"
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
          </section>

          <div className="adm-pagination" aria-label="Phân trang nhật ký kiểm toán">
            <span>
              Trang <strong>{data.page}</strong> / {pageCount} · Tổng{" "}
              <strong>{data.total.toLocaleString("vi-VN")}</strong> bản ghi
            </span>
            <div className="adm-pagination-btns">
              <button
                type="button"
                className="adm-btn adm-btn-sm"
                disabled={page <= 1}
                onClick={() => setPage((current) => current - 1)}
              >
                Trước
              </button>
              <button
                type="button"
                className="adm-btn adm-btn-sm"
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
                className="adm-btn adm-btn-sm"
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
                <span>
                  {new Date(selectedLog.created_at).toLocaleString("vi-VN")}
                </span>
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
                <span>
                  {selectedLog.entity_type} · {selectedLog.entity_id}
                </span>
              </div>
            </div>

            {(selectedLog.detail.before !== undefined ||
              selectedLog.detail.after !== undefined) && (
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

            {typeof selectedLog.detail.reason === "string" &&
              selectedLog.detail.reason.trim() && (
                <div className="audit-diff-item">
                  <strong>Lý do ghi nhận</strong>
                  <span>{selectedLog.detail.reason}</span>
                </div>
              )}

            <div>
              <strong
                style={{
                  display: "block",
                  fontSize: 11.5,
                  textTransform: "uppercase",
                  letterSpacing: "0.04em",
                  marginBottom: 8,
                  color: "#64748b",
                }}
              >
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
