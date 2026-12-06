import { useCallback, useEffect, useState } from "react";
import { Activity, BarChart3, RefreshCw } from "lucide-react";
import {
  adminService,
  type AdminAiOverview,
  type AdminAiTurnPage,
  type AiModeFilter,
  type AiStatusFilter,
} from "../../lib/api";
import { AdminPageHeader } from "../../features/admin/components/AdminUi";
import { AiOverviewTab } from "../../features/admin/ai-analytics/AiOverviewTab";
import { AiTurnsTab } from "../../features/admin/ai-analytics/AiTurnsTab";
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
  { value: "admin", label: "Quản trị" },
];

const TURNS_PAGE_SIZE = 25;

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

  return (
    <div className="adm-page ai-admin-page">
      <AdminPageHeader
        eyebrow="GIÁM SÁT AI ASSISTANT"
        title="Thống kê lượt hỏi & Hiệu năng AI"
        description="Theo dõi lưu lượng hỏi đáp, độ hài lòng phản hồi, độ trễ, token, tần suất sử dụng tool và tỷ lệ lỗi."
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
          Tổng quan &amp; Hiệu năng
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
        <AiOverviewTab
          overview={overview}
          loading={loadingOverview}
          error={overviewError}
          onRetry={loadOverview}
        />
      ) : (
        <AiTurnsTab
          turnsData={turnsData}
          loading={loadingTurns}
          error={turnsError}
          turnStatus={turnStatus}
          turnErrorType={turnErrorType}
          turnPage={turnPage}
          onStatusChange={(status) => {
            setTurnStatus(status);
            setTurnPage(1);
          }}
          onErrorTypeChange={(errorType) => {
            setTurnErrorType(errorType);
            setTurnPage(1);
          }}
          onPageChange={setTurnPage}
          onRetry={loadTurns}
        />
      )}
    </div>
  );
}
