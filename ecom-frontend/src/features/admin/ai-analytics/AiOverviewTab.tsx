import { useMemo } from "react";
import { AlertTriangle, Bot, Clock, Cpu, ThumbsUp, Users } from "lucide-react";
import type { AdminAiOverview } from "../../../lib/api";
import { DailyTurnsChart, fmtInt, fmtPercent } from "./AiCharts";

interface AiOverviewTabProps {
  overview: AdminAiOverview | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

export function AiOverviewTab({ overview, loading, error, onRetry }: AiOverviewTabProps) {
  const maxToolCalls = useMemo(
    () => Math.max(1, ...(overview?.tool_usage.map((t) => t.call_count) ?? [1])),
    [overview],
  );
  const maxErrors = useMemo(
    () => Math.max(1, ...(overview?.errors_by_type.map((e) => e.count) ?? [1])),
    [overview],
  );

  if (loading) {
    return (
      <div className="workspace-card" role="status">
        <p>Đang tải thống kê AI Assistant...</p>
      </div>
    );
  }
  if (error) {
    return (
      <div className="workspace-card">
        <p role="alert">{error}</p>
        <button type="button" className="ai-btn" onClick={onRetry}>Thử lại</button>
      </div>
    );
  }
  if (!overview) return null;

  const upCount = overview.feedback_up_count ?? 0;
  const downCount = overview.feedback_down_count ?? 0;
  const satisfaction =
    overview.satisfaction_rate != null ? fmtPercent(overview.satisfaction_rate) : "—";

  return (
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
            {fmtInt(overview.by_mode.seller?.turns ?? 0)} · Quản trị:{" "}
            {fmtInt(overview.by_mode.admin?.turns ?? 0)}
          </div>
        </div>

        <div className="ai-kpi-card">
          <div className="ai-kpi-top">
            <span className="ai-kpi-label">Độ hài lòng (Feedback)</span>
            <span className="ai-kpi-icon"><ThumbsUp size={16} /></span>
          </div>
          <div className="ai-kpi-value">{satisfaction}</div>
          <div className="ai-kpi-sub">
            👍 {fmtInt(upCount)} hữu ích · 👎 {fmtInt(downCount)} chưa tốt
          </div>
        </div>

        <div className="ai-kpi-card">
          <div className="ai-kpi-top">
            <span className="ai-kpi-label">Người dùng &amp; Phiên</span>
            <span className="ai-kpi-icon"><Users size={16} /></span>
          </div>
          <div className="ai-kpi-value">{fmtInt(overview.active_users)}</div>
          <div className="ai-kpi-sub">
            {fmtInt(overview.total_conversations)} hội thoại · TB {overview.avg_turns_per_conversation} lượt/phiên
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
          <div className="ai-kpi-sub">Trung bình: {Math.round(overview.latency_avg_ms)} ms</div>
        </div>

        <div className="ai-kpi-card">
          <div className="ai-kpi-top">
            <span className="ai-kpi-label">Tổng Token</span>
            <span className="ai-kpi-icon"><Cpu size={16} /></span>
          </div>
          <div className="ai-kpi-value">{fmtInt(overview.input_tokens + overview.output_tokens)}</div>
          <div className="ai-kpi-sub">
            In: {fmtInt(overview.input_tokens)} · Out: {fmtInt(overview.output_tokens)} · Cache:{" "}
            {fmtPercent(overview.cache_hit_rate)}
          </div>
        </div>
      </div>

      <div className="ai-panel">
        <div className="ai-panel-head">
          <h3>Xu hướng lượt hỏi AI theo ngày ({overview.days} ngày gần nhất)</h3>
          <div className="ai-legend">
            <span className="ai-legend-item"><span className="ai-dot customer" /> Khách hàng</span>
            <span className="ai-legend-item"><span className="ai-dot seller" /> Người bán</span>
            <span className="ai-legend-item"><span className="ai-dot error" /> Có lượt lỗi</span>
          </div>
        </div>
        <DailyTurnsChart series={overview.daily_series} />
      </div>

      <div className="ai-grid-2">
        <div className="ai-panel">
          <div className="ai-panel-head">
            <h3>Tần suất gọi Tool</h3>
            <small className="muted">
              TB {overview.avg_tool_rounds} vòng/lượt · Lỗi tool: {fmtPercent(overview.tool_error_rate)} (
              {fmtInt(overview.total_tool_errors)}/{fmtInt(overview.total_tool_calls)})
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
          <h3>Hiệu năng theo Model &amp; Phiên bản Prompt</h3>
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
  );
}
