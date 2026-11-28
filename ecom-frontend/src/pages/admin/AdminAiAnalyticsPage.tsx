import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  Check,
  Clock,
  Copy,
  Cpu,
  RefreshCw,
  Users,
} from "lucide-react";
import {
  adminService,
  type AdminAiOverview,
  type AdminAiTurnPage,
  type AiDailyPoint,
  type AiModeFilter,
  type AiStatusFilter,
} from "../../lib/api";
import { AdminPageHeader } from "../../features/admin/components/AdminUi";
import { toast } from "../../lib/toast";
import "../../styles/admin-ai-analytics.css";

type ActiveTab = "overview" | "turns";
type DayWindow = 1 | 7 | 30 | 90;

const DAY_OPTIONS: { value: DayWindow; label: string }[] = [
  { value: 1, label: "24 giờ" },
  { value: 7, label: "7 ngày" },
  { value: 30, label: "30 ngày" },
  { value: 90, label: "90 ngày" },
];

const MODE_OPTIONS: { value: AiModeFilter; label: string }[] = [
  { value: "all", label: "Tất cả" },
  { value: "customer", label: "Khách hàng" },
  { value: "seller", label: "Người bán" },
];

const TURNS_PAGE_SIZE = 25;

function fmtInt(value: number): string {
  return value.toLocaleString("vi-VN");
}

function fmtPercent(ratio: number): string {
  return `${(ratio * 100).toFixed(1)}%`;
}

function fmtDate(value: string): string {
  return new Date(value).toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function shortDate(isoDate: string): string {
  const parts = isoDate.split("-");
  return parts.length === 3 ? `${parts[2]}/${parts[1]}` : isoDate;
}

function CopyableTraceId({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);

  async function onCopy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      toast.success("Đã sao chép Trace ID.");
      window.setTimeout(() => setCopied(false), 1400);
    } catch {
      toast.error("Không thể sao chép Trace ID.");
    }
  }

  const label = value.length > 14 ? `${value.slice(0, 8)}…${value.slice(-4)}` : value;
  return (
    <span className="ai-copy-chip" title={value}>
      <span>{label}</span>
      <button type="button" onClick={() => void onCopy()} aria-label={`Sao chép trace ${value}`}>
        {copied ? <Check size={12} /> : <Copy size={12} />}
      </button>
    </span>
  );
}

function DailyTurnsChart({ series }: { series: AiDailyPoint[] }) {
  const maxVal = useMemo(
    () => Math.max(1, ...series.map((d) => d.total_turns)),
    [series],
  );

  if (series.length === 0) {
    return <p className="muted">Chưa có dữ liệu theo ngày trong khoảng thời gian này.</p>;
  }

  const width = Math.max(540, series.length * 24);
  const height = 210;
  const padLeft = 36;
  const padRight = 14;
  const padTop = 16;
  const padBottom = 34;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;
  const step = chartW / series.length;
  const barW = Math.max(4, Math.min(26, step * 0.62));
  const labelStride = Math.max(1, Math.ceil(series.length / 10));

  return (
    <div className="ai-chart-wrap">
      <svg
        className="ai-chart-svg"
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Biểu đồ lượt hỏi AI theo ngày"
      >
        {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
          const y = padTop + chartH * (1 - tick);
          const tickVal = Math.round(maxVal * tick);
          return (
            <g key={tick}>
              <line
                x1={padLeft}
                x2={width - padRight}
                y1={y}
                y2={y}
                stroke="#e2e8f0"
                strokeDasharray={tick === 0 ? undefined : "3 3"}
              />
              <text
                x={padLeft - 6}
                y={y + 4}
                textAnchor="end"
                fontSize="10"
                fill="#64748b"
              >
                {tickVal}
              </text>
            </g>
          );
        })}

        {series.map((point, idx) => {
          const x = padLeft + idx * step + (step - barW) / 2;
          const totalH = (point.total_turns / maxVal) * chartH;
          const customerH = (point.customer_turns / maxVal) * chartH;
          const sellerH = (point.seller_turns / maxVal) * chartH;
          const baseY = padTop + chartH;
          const customerY = baseY - customerH;
          const sellerY = customerY - sellerH;
          const showLabel = idx % labelStride === 0 || idx === series.length - 1;

          return (
            <g key={point.date}>
              <title>
                {`${point.date}: ${point.total_turns} lượt (Khách: ${point.customer_turns}, Shop: ${point.seller_turns}, Lỗi: ${point.error_turns}, TB: ${point.avg_latency_ms}ms)`}
              </title>
              {customerH > 0 && (
                <rect
                  x={x}
                  y={customerY}
                  width={barW}
                  height={customerH}
                  rx={3}
                  fill="#1e3a5f"
                />
              )}
              {sellerH > 0 && (
                <rect
                  x={x}
                  y={sellerY}
                  width={barW}
                  height={sellerH}
                  rx={3}
                  fill="#0f766e"
                />
              )}
              {point.error_turns > 0 && (
                <circle
                  cx={x + barW / 2}
                  cy={Math.max(padTop + 4, baseY - totalH - 6)}
                  r={3.5}
                  fill="#e11d48"
                />
              )}
              {showLabel && (
                <text
                  x={x + barW / 2}
                  y={height - 10}
                  textAnchor="middle"
                  fontSize="10"
                  fill="#64748b"
                >
                  {shortDate(point.date)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export default function AdminAiAnalyticsPage() {
  const [tab, setTab] = useState<ActiveTab>("overview");
  const [days, setDays] = useState<DayWindow>(7);
  const [mode, setMode] = useState<AiModeFilter>("all");

  const [overview, setOverview] = useState<AdminAiOverview | null>(null);
  const [loadingOverview, setLoadingOverview] = useState(true);
  const [overviewError, setOverviewError] = useState<string | null>(null);

  const [turnStatus, setTurnStatus] = useState<AiStatusFilter>("all");
  const [turnErrorType, setTurnErrorType] = useState("");
  const [turnPage, setTurnPage] = useState(1);
  const [turnsData, setTurnsData] = useState<AdminAiTurnPage | null>(null);
  const [loadingTurns, setLoadingTurns] = useState(false);
  const [turnsError, setTurnsError] = useState<string | null>(null);

  const loadOverview = useCallback(() => {
    setLoadingOverview(true);
    setOverviewError(null);
    adminService
      .getAiOverview(days, mode)
      .then((data) => setOverview(data))
      .catch(() => {
        const message = "Không thể tải dữ liệu thống kê AI Assistant.";
        setOverviewError(message);
        toast.error(message, { id: "admin-ai-overview-error" });
      })
      .finally(() => setLoadingOverview(false));
  }, [days, mode]);

  const loadTurns = useCallback(() => {
    setLoadingTurns(true);
    setTurnsError(null);
    adminService
      .listAiTurns({
        page: turnPage,
        page_size: TURNS_PAGE_SIZE,
        mode,
        status: turnStatus,
        error_type: turnErrorType || undefined,
      })
      .then((data) => setTurnsData(data))
      .catch(() => {
        const message = "Không thể tải nhật ký telemetry lượt gọi AI.";
        setTurnsError(message);
        toast.error(message, { id: "admin-ai-turns-error" });
      })
      .finally(() => setLoadingTurns(false));
  }, [mode, turnErrorType, turnPage, turnStatus]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (tab === "turns") {
      loadTurns();
    }
  }, [tab, loadTurns]);

  const maxToolCalls = useMemo(
    () => Math.max(1, ...(overview?.tool_usage.map((t) => t.call_count) ?? [1])),
    [overview],
  );
  const maxErrors = useMemo(
    () => Math.max(1, ...(overview?.errors_by_type.map((e) => e.count) ?? [1])),
    [overview],
  );
  const turnPageCount = turnsData
    ? Math.max(1, Math.ceil(turnsData.total / turnsData.page_size))
    : 1;

  return (
    <div className="adm-page ai-admin-page">
      <AdminPageHeader
        eyebrow="GIÁM SÁT AI ASSISTANT"
        title="Thống kê lượt hỏi & Hiệu năng AI"
        description="Theo dõi lưu lượng hỏi đáp, độ trễ phản hồi, mức tiêu thụ token, tần suất sử dụng tool và tỷ lệ lỗi."
        actions={
          <button
            type="button"
            className="adm-btn"
            onClick={() => {
              loadOverview();
              if (tab === "turns") loadTurns();
            }}
            disabled={loadingOverview || loadingTurns}
          >
            <RefreshCw size={14} className={loadingOverview || loadingTurns ? "rec-spin" : ""} />
            Làm mới
          </button>
        }
      />

      <div className="ai-toolbar">
        <div className="ai-toolbar-group">
          <div className="ai-segmented" role="group" aria-label="Khoảng thời gian">
            {DAY_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                className={days === opt.value ? "active" : ""}
                onClick={() => setDays(opt.value)}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <div className="ai-segmented" role="group" aria-label="Chế độ trợ lý">
            {MODE_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                className={mode === opt.value ? "active" : ""}
                onClick={() => {
                  setMode(opt.value);
                  setTurnPage(1);
                }}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="ai-tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "overview"}
          className={tab === "overview" ? "active" : ""}
          onClick={() => setTab("overview")}
        >
          <BarChart3 size={15} />
          Tổng quan & Hiệu năng
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "turns"}
          className={tab === "turns" ? "active" : ""}
          onClick={() => setTab("turns")}
        >
          <Activity size={15} />
          Nhật ký lượt gọi (Telemetry)
        </button>
      </div>

      {tab === "overview" ? (
        loadingOverview ? (
          <div className="workspace-card" role="status">
            <p>Đang tải thống kê AI Assistant...</p>
          </div>
        ) : overviewError ? (
          <div className="workspace-card">
            <p role="alert">{overviewError}</p>
            <button type="button" className="ai-btn" onClick={loadOverview}>
              Thử lại
            </button>
          </div>
        ) : overview ? (
          <>
            <div className="ai-kpi-grid">
              <div className="ai-kpi-card">
                <div className="ai-kpi-top">
                  <span className="ai-kpi-label">Tổng lượt hỏi</span>
                  <span className="ai-kpi-icon"><Bot size={16} /></span>
                </div>
                <div className="ai-kpi-value">{fmtInt(overview.total_turns)}</div>
                <div className="ai-kpi-sub">
                  Khách: {fmtInt(overview.by_mode.customer?.turns ?? 0)} · Shop:{" "}
                  {fmtInt(overview.by_mode.seller?.turns ?? 0)}
                </div>
              </div>

              <div className="ai-kpi-card">
                <div className="ai-kpi-top">
                  <span className="ai-kpi-label">Người dùng & Phiên</span>
                  <span className="ai-kpi-icon"><Users size={16} /></span>
                </div>
                <div className="ai-kpi-value">{fmtInt(overview.active_users)}</div>
                <div className="ai-kpi-sub">
                  {fmtInt(overview.total_conversations)} hội thoại · TB{" "}
                  {overview.avg_turns_per_conversation} lượt/phiên
                </div>
              </div>

              <div className={`ai-kpi-card ${overview.error_rate > 0.05 ? "danger" : ""}`}>
                <div className="ai-kpi-top">
                  <span className="ai-kpi-label">Tỷ lệ lỗi</span>
                  <span className="ai-kpi-icon"><AlertTriangle size={16} /></span>
                </div>
                <div className="ai-kpi-value">{fmtPercent(overview.error_rate)}</div>
                <div className="ai-kpi-sub">
                  Thành công: {fmtInt(overview.ok_turns)} · Lỗi: {fmtInt(overview.error_turns)}
                </div>
              </div>

              <div className="ai-kpi-card">
                <div className="ai-kpi-top">
                  <span className="ai-kpi-label">Độ trễ P50 / P95</span>
                  <span className="ai-kpi-icon"><Clock size={16} /></span>
                </div>
                <div className="ai-kpi-value">
                  {Math.round(overview.latency_p50_ms)} / {Math.round(overview.latency_p95_ms)} ms
                </div>
                <div className="ai-kpi-sub">
                  Trung bình: {Math.round(overview.latency_avg_ms)} ms
                </div>
              </div>

              <div className="ai-kpi-card">
                <div className="ai-kpi-top">
                  <span className="ai-kpi-label">Tổng Token</span>
                  <span className="ai-kpi-icon"><Cpu size={16} /></span>
                </div>
                <div className="ai-kpi-value">
                  {fmtInt(overview.input_tokens + overview.output_tokens)}
                </div>
                <div className="ai-kpi-sub">
                  In: {fmtInt(overview.input_tokens)} · Out: {fmtInt(overview.output_tokens)} ·
                  Cache: {fmtPercent(overview.cache_hit_rate)}
                </div>
              </div>
            </div>

            <div className="ai-panel">
              <div className="ai-panel-head">
                <h3>Xu hướng lượt hỏi AI theo ngày ({overview.days} ngày gần nhất)</h3>
                <div className="ai-legend">
                  <span className="ai-legend-item">
                    <span className="ai-dot customer" /> Khách hàng
                  </span>
                  <span className="ai-legend-item">
                    <span className="ai-dot seller" /> Người bán
                  </span>
                  <span className="ai-legend-item">
                    <span className="ai-dot error" /> Có lượt lỗi
                  </span>
                </div>
              </div>
              <DailyTurnsChart series={overview.daily_series} />
            </div>

            <div className="ai-grid-2">
              <div className="ai-panel">
                <div className="ai-panel-head">
                  <h3>Tần suất gọi Tool</h3>
                  <small className="muted">
                    TB {overview.avg_tool_rounds} vòng/lượt · Lỗi tool:{" "}
                    {fmtPercent(overview.tool_error_rate)} ({fmtInt(overview.total_tool_errors)}/
                    {fmtInt(overview.total_tool_calls)})
                  </small>
                </div>
                {overview.tool_usage.length === 0 ? (
                  <p className="muted">Chưa có lượt gọi tool nào trong khoảng thời gian này.</p>
                ) : (
                  <div className="ai-bar-list">
                    {overview.tool_usage.map((item) => (
                      <div className="ai-bar-row" key={item.tool_name}>
                        <div className="ai-bar-meta">
                          <code>{item.tool_name}</code>
                          <strong>{fmtInt(item.call_count)} lần</strong>
                        </div>
                        <div className="ai-bar-track">
                          <div
                            className="ai-bar-fill"
                            style={{ width: `${Math.max(4, (item.call_count / maxToolCalls) * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="ai-panel">
                <div className="ai-panel-head">
                  <h3>Phân bố loại lỗi</h3>
                  <small className="muted">Tổng {fmtInt(overview.error_turns)} lượt lỗi</small>
                </div>
                {overview.errors_by_type.length === 0 ? (
                  <p className="muted">Không ghi nhận lỗi nào trong khoảng thời gian này.</p>
                ) : (
                  <div className="ai-bar-list">
                    {overview.errors_by_type.map((item) => (
                      <div className="ai-bar-row" key={item.error_type}>
                        <div className="ai-bar-meta">
                          <code>{item.error_type}</code>
                          <strong>{fmtInt(item.count)} lượt</strong>
                        </div>
                        <div className="ai-bar-track">
                          <div
                            className="ai-bar-fill danger"
                            style={{ width: `${Math.max(6, (item.count / maxErrors) * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="ai-panel">
              <div className="ai-panel-head">
                <h3>Hiệu năng theo Model & Phiên bản Prompt</h3>
              </div>
              {overview.by_model_prompt.length === 0 ? (
                <p className="muted">Chưa có dữ liệu model/prompt.</p>
              ) : (
                <div className="table-scroll">
                  <table className="workspace-table">
                    <thead>
                      <tr>
                        <th>Model</th>
                        <th>Prompt version</th>
                        <th>Lượt hỏi</th>
                        <th>Lượt lỗi</th>
                        <th>Độ trễ TB</th>
                        <th>Tổng Token</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.by_model_prompt.map((row) => (
                        <tr key={`${row.model}:${row.prompt_version}`}>
                          <td><code>{row.model}</code></td>
                          <td><span className="ai-badge neutral">{row.prompt_version}</span></td>
                          <td>{fmtInt(row.turns)}</td>
                          <td>{fmtInt(row.error_turns)}</td>
                          <td>{Math.round(row.avg_latency_ms)} ms</td>
                          <td>{fmtInt(row.total_tokens)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        ) : null
      ) : (
        <div className="ai-panel">
          <div className="ai-panel-head">
            <h3>Nhật ký telemetry từng lượt gọi</h3>
            <div className="ai-toolbar-group">
              <select
                className="ai-select"
                aria-label="Lọc trạng thái"
                value={turnStatus}
                onChange={(e) => {
                  setTurnStatus(e.target.value as AiStatusFilter);
                  setTurnPage(1);
                }}
              >
                <option value="all">Mọi trạng thái</option>
                <option value="ok">Thành công</option>
                <option value="error">Lỗi</option>
              </select>
              <select
                className="ai-select"
                aria-label="Lọc loại lỗi"
                value={turnErrorType}
                onChange={(e) => {
                  setTurnErrorType(e.target.value);
                  setTurnPage(1);
                }}
              >
                <option value="">Mọi loại lỗi</option>
                {(turnsData?.available_error_types ?? []).map((err) => (
                  <option key={err} value={err}>
                    {err}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {loadingTurns ? (
            <p>Đang tải danh sách lượt gọi...</p>
          ) : turnsError ? (
            <div>
              <p role="alert">{turnsError}</p>
              <button type="button" className="ai-btn" onClick={loadTurns}>
                Thử lại
              </button>
            </div>
          ) : !turnsData || turnsData.items.length === 0 ? (
            <p className="muted">Chưa có bản ghi telemetry phù hợp với bộ lọc.</p>
          ) : (
            <>
              <div className="table-scroll">
                <table className="workspace-table">
                  <thead>
                    <tr>
                      <th>Thời gian</th>
                      <th>Trace ID</th>
                      <th>Chế độ</th>
                      <th>Trạng thái</th>
                      <th>Độ trễ</th>
                      <th>Tools</th>
                      <th>Tokens (In/Out/Cache)</th>
                      <th>Model / Prompt</th>
                    </tr>
                  </thead>
                  <tbody>
                    {turnsData.items.map((turn) => (
                      <tr key={turn.id}>
                        <td><small>{fmtDate(turn.created_at)}</small></td>
                        <td><CopyableTraceId value={turn.trace_id} /></td>
                        <td>
                          <span className={`ai-badge ${turn.mode}`}>
                            {turn.mode === "seller" ? "Người bán" : "Khách hàng"}
                          </span>
                        </td>
                        <td>
                          <span className={`ai-badge ${turn.status}`}>
                            {turn.status === "ok" ? "Thành công" : turn.error_type || "Lỗi"}
                          </span>
                        </td>
                        <td>{fmtInt(turn.duration_ms)} ms</td>
                        <td>
                          <div className="ai-tool-chips">
                            {turn.tools_used.length === 0 ? (
                              <small className="muted">—</small>
                            ) : (
                              turn.tools_used.map((tool, i) => (
                                <span className="ai-tool-chip" key={`${tool}-${i}`}>
                                  {tool}
                                </span>
                              ))
                            )}
                          </div>
                        </td>
                        <td>
                          <small>
                            {fmtInt(turn.input_tokens)} / {fmtInt(turn.output_tokens)} /{" "}
                            {fmtInt(turn.cached_tokens)}
                          </small>
                        </td>
                        <td>
                          <small>
                            {turn.model || "—"} ({turn.prompt_version || "—"})
                          </small>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="ai-pagination">
                <span>
                  Trang {turnsData.page} / {turnPageCount} · Tổng {fmtInt(turnsData.total)} lượt
                </span>
                <div className="ai-pagination-buttons">
                  <button
                    type="button"
                    className="ai-btn"
                    disabled={turnPage <= 1}
                    onClick={() => setTurnPage((p) => p - 1)}
                  >
                    Trước
                  </button>
                  <button
                    type="button"
                    className="ai-btn"
                    disabled={turnPage >= turnPageCount}
                    onClick={() => setTurnPage((p) => p + 1)}
                  >
                    Tiếp
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
