import { useMemo, useState } from "react";
import type { AdminAiTurnPage, AiStatusFilter } from "../../../lib/api";
import type { AiFeedbackFilter } from "../../../lib/api/services/adminAiTypes";
import { CopyableTraceId, fmtDate, fmtInt, modeLabel } from "./AiCharts";

interface AiTurnsTabProps {
  turnsData: AdminAiTurnPage | null;
  loading: boolean;
  error: string | null;
  turnStatus: AiStatusFilter;
  turnErrorType: string;
  turnPage: number;
  onStatusChange: (status: AiStatusFilter) => void;
  onErrorTypeChange: (errorType: string) => void;
  onPageChange: (page: number) => void;
  onRetry: () => void;
}

export function AiTurnsTab({
  turnsData,
  loading,
  error,
  turnStatus,
  turnErrorType,
  turnPage,
  onStatusChange,
  onErrorTypeChange,
  onPageChange,
  onRetry,
}: AiTurnsTabProps) {
  const [feedbackFilter, setFeedbackFilter] = useState<AiFeedbackFilter>("all");
  const turnPageCount = turnsData ? Math.max(1, Math.ceil(turnsData.total / turnsData.page_size)) : 1;

  const visibleItems = useMemo(() => {
    const items = turnsData?.items ?? [];
    if (feedbackFilter === "all") return items;
    return items.filter((item) => item.user_feedback === feedbackFilter);
  }, [feedbackFilter, turnsData]);

  return (
    <div className="ai-panel">
      <div className="ai-panel-head">
        <h3>Nhật ký telemetry từng lượt gọi</h3>
        <div className="ai-toolbar-group">
          <select
            className="ai-select"
            aria-label="Lọc trạng thái"
            value={turnStatus}
            onChange={(e) => onStatusChange(e.target.value as AiStatusFilter)}
          >
            <option value="all">Mọi trạng thái</option>
            <option value="ok">Thành công</option>
            <option value="error">Lỗi</option>
          </select>
          <select
            className="ai-select"
            aria-label="Lọc phản hồi"
            value={feedbackFilter}
            onChange={(e) => setFeedbackFilter(e.target.value as AiFeedbackFilter)}
          >
            <option value="all">Mọi phản hồi</option>
            <option value="up">👍 Hữu ích</option>
            <option value="down">👎 Chưa tốt</option>
          </select>
          <select
            className="ai-select"
            aria-label="Lọc loại lỗi"
            value={turnErrorType}
            onChange={(e) => onErrorTypeChange(e.target.value)}
          >
            <option value="">Mọi loại lỗi</option>
            {(turnsData?.available_error_types ?? []).map((err) => (
              <option key={err} value={err}>{err}</option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <p>Đang tải danh sách lượt gọi...</p>
      ) : error ? (
        <div>
          <p role="alert">{error}</p>
          <button type="button" className="ai-btn" onClick={onRetry}>Thử lại</button>
        </div>
      ) : !turnsData || visibleItems.length === 0 ? (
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
                  <th>Phản hồi</th>
                  <th>Độ trễ</th>
                  <th>Tools</th>
                  <th>Tokens (In/Out/Cache)</th>
                  <th>Model / Prompt</th>
                </tr>
              </thead>
              <tbody>
                {visibleItems.map((turn) => (
                  <tr key={turn.id}>
                    <td><small>{fmtDate(turn.created_at)}</small></td>
                    <td><CopyableTraceId value={turn.trace_id} /></td>
                    <td>
                      <span className={`ai-badge ${turn.mode}`}>{modeLabel(turn.mode)}</span>
                    </td>
                    <td>
                      <span className={`ai-badge ${turn.status}`}>
                        {turn.status === "ok" ? "Thành công" : turn.error_type || "Lỗi"}
                      </span>
                    </td>
                    <td title={turn.feedback_note || undefined}>
                      {turn.user_feedback === "up" ? (
                        <span className="ai-badge ok">👍 Hữu ích</span>
                      ) : turn.user_feedback === "down" ? (
                        <span className="ai-badge error">👎 Chưa tốt</span>
                      ) : (
                        <small className="muted">—</small>
                      )}
                    </td>
                    <td>{fmtInt(turn.duration_ms)} ms</td>
                    <td>
                      <div className="ai-tool-chips">
                        {turn.tools_used.length === 0 ? (
                          <small className="muted">—</small>
                        ) : (
                          turn.tools_used.map((tool, i) => (
                            <span className="ai-tool-chip" key={`${tool}-${i}`}>{tool}</span>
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
                      <small>{turn.model || "—"} ({turn.prompt_version || "—"})</small>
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
                onClick={() => onPageChange(turnPage - 1)}
              >
                Trước
              </button>
              <button
                type="button"
                className="ai-btn"
                disabled={turnPage >= turnPageCount}
                onClick={() => onPageChange(turnPage + 1)}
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
