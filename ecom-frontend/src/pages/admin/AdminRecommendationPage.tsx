import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Cpu,
  Database,
  Layers,
  Play,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  ApiError,
  adminService,
  type ActiveDeploymentRead,
  type DatasetExtractionRead,
  type RecommendationModelSummary,
  type TrainingJobCreate,
  type TrainingJobRead,
} from "../../lib/api";
import { Field, PageHeading } from "../../features/marketplace/components/WorkspaceLayout";
import "../../styles/admin-recommendation.css";

type ActiveTab = "models" | "pipeline" | "jobs";

type MetricBundle = {
  hit_rate_at_10?: number | null;
  recall_at_10?: number | null;
  ndcg_at_10?: number | null;
  [key: string]: number | null | undefined;
};

type ParsedEvaluation = {
  k: number;
  metrics: MetricBundle | null;
  baselines: Record<string, MetricBundle> | null;
  catalogCoverage: number | null;
  trainOrders: number | null;
  testOrders: number | null;
  evaluatedUsers: number | null;
  evaluatedInteractions: number | null;
  unevaluableInteractions: number | null;
};

const ACTIVE_STATUSES = new Set(["queued", "running"]);
const TERMINAL_STATUSES = new Set(["succeeded", "failed"]);
const LOOKBACK_PRESETS = [30, 90, 180, 365];

const BASELINE_LABELS: Record<string, string> = {
  hybrid: "Hybrid (Chính)",
  co_purchase_only: "Co-purchase only",
  content_only: "Content TF-IDF only",
  popularity: "Popularity (Baseline)",
};

const BASELINE_ORDER = ["hybrid", "co_purchase_only", "content_only", "popularity"];

function dateLabel(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function durationLabel(start: string | null, end: string | null): string {
  if (!start || !end) return "—";
  const seconds = Math.max(0, Math.round((new Date(end).getTime() - new Date(start).getTime()) / 1000));
  if (seconds < 60) return `${seconds}s`;
  const mins = Math.floor(seconds / 60);
  const rem = seconds % 60;
  return `${mins}p ${rem}s`;
}

function shortId(value: string, head = 10, tail = 6): string {
  if (value.length <= head + tail + 3) return value;
  return `${value.slice(0, head)}…${value.slice(-tail)}`;
}

function formatPercent(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${(value * 100).toFixed(1)}%`;
}

const ERROR_CODE_MESSAGES: Record<string, string> = {
  dataset_extraction_job_not_found: "Không tìm thấy bản ghi trích xuất dataset.",
  dataset_extraction_job_active: "Không thể xóa lượt trích xuất dataset đang chạy hoặc đang chờ.",
  dataset_in_use_by_training_job: "Không thể xóa dataset vì đang có lượt huấn luyện sử dụng dataset này.",
  model_not_found: "Không tìm thấy phiên bản mô hình này.",
  model_currently_active: "Không thể xóa mô hình đang phục vụ trên production. Hãy kích hoạt phiên bản khác trước.",
  model_artifact_invalid: "Artifact mô hình không hợp lệ.",
  recommendation_unavailable: "Dịch vụ Recommendation hiện không khả dụng. Vui lòng thử lại sau.",
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const detail = (error.body as { detail?: unknown } | undefined)?.detail;
    if (detail && typeof detail === "object" && "code" in detail) {
      const code = String((detail as { code: unknown }).code);
      if (code in ERROR_CODE_MESSAGES) return ERROR_CODE_MESSAGES[code];
    }
    return error.message;
  }
  return "Không thể kết nối API quản trị Recommendation.";
}

function statusMeta(status: string): { label: string; tone: "good" | "running" | "warn" | "danger" | "neutral" } {
  switch (status) {
    case "active":
      return { label: "Đang phục vụ", tone: "good" };
    case "succeeded":
    case "completed":
      return { label: "Hoàn tất", tone: "good" };
    case "evaluated":
      return { label: "Đã đánh giá", tone: "good" };
    case "running":
    case "exporting":
    case "uploading":
    case "submitting":
    case "polling":
      return { label: "Đang chạy", tone: "running" };
    case "queued":
      return { label: "Đang chờ", tone: "warn" };
    case "not_evaluated":
      return { label: "Chưa đánh giá", tone: "warn" };
    case "failed":
      return { label: "Thất bại", tone: "danger" };
    default:
      return { label: status, tone: "neutral" };
  }
}

function StatusBadge({ status, showDot = false }: { status: string; showDot?: boolean }) {
  const { label, tone } = statusMeta(status);
  return (
    <span className={`rec-badge ${tone}`}>
      {showDot && (tone === "running" || tone === "good") && (
        <span className={`rec-pulse-dot ${tone === "good" ? "good" : ""}`} />
      )}
      {label}
    </span>
  );
}

function CopyableId({ value, head = 10, tail = 6 }: { value: string; head?: number; tail?: number }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard unavailable in insecure context
    }
  }

  return (
    <span className="rec-id-chip" title={value}>
      <span>{shortId(value, head, tail)}</span>
      <button
        type="button"
        className="rec-copy-btn"
        onClick={() => void copy()}
        aria-label={`Sao chép ${value}`}
        title={copied ? "Đã sao chép" : "Sao chép mã đầy đủ"}
      >
        {copied ? <Check size={12} /> : <Copy size={12} />}
      </button>
    </span>
  );
}

function datasetMetadata(result: Record<string, unknown> | null): Record<string, unknown> | null {
  if (!result) return null;
  const nested = result.metadata;
  if (nested && typeof nested === "object" && !Array.isArray(nested)) {
    return nested as Record<string, unknown>;
  }
  return result;
}

function datasetSnapshotAt(result: Record<string, unknown> | null): string | null {
  const meta = datasetMetadata(result);
  if (!meta) return null;
  if (typeof meta.snapshot_at === "string") return meta.snapshot_at;
  if (typeof meta.captured_at === "string") return meta.captured_at;
  return null;
}

function datasetStats(result: Record<string, unknown> | null): {
  products: number | null;
  purchases: number | null;
  orders: number | null;
} {
  const meta = datasetMetadata(result);
  if (!meta) return { products: null, purchases: null, orders: null };
  const products =
    typeof meta.catalog_product_count === "number"
      ? meta.catalog_product_count
      : typeof meta.product_count === "number"
        ? meta.product_count
        : null;
  const purchases =
    typeof meta.purchase_row_count === "number"
      ? meta.purchase_row_count
      : typeof meta.interaction_count === "number"
        ? meta.interaction_count
        : null;
  const orders = typeof meta.delivered_order_count === "number" ? meta.delivered_order_count : null;
  return { products, purchases, orders };
}

function datasetCountsLabel(result: Record<string, unknown> | null): string {
  const { products, purchases, orders } = datasetStats(result);
  if (products === null && purchases === null) return "—";
  const parts: string[] = [];
  if (products !== null) parts.push(`${products} SP`);
  if (purchases !== null) parts.push(`${purchases} dòng mua`);
  if (orders !== null) parts.push(`${orders} đơn`);
  return parts.join(" · ");
}

function parseEvaluation(result: Record<string, unknown> | null): ParsedEvaluation | null {
  if (!result) return null;
  const raw = result.evaluation;
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const ev = raw as Record<string, unknown>;
  const k = typeof ev.k === "number" ? ev.k : 10;
  const metrics =
    ev.metrics && typeof ev.metrics === "object" && !Array.isArray(ev.metrics)
      ? (ev.metrics as MetricBundle)
      : null;
  const baselines =
    ev.baselines && typeof ev.baselines === "object" && !Array.isArray(ev.baselines)
      ? (ev.baselines as Record<string, MetricBundle>)
      : null;
  return {
    k,
    metrics,
    baselines,
    catalogCoverage: typeof ev.catalog_coverage === "number" ? ev.catalog_coverage : null,
    trainOrders: typeof ev.train_order_count === "number" ? ev.train_order_count : null,
    testOrders: typeof ev.test_order_count === "number" ? ev.test_order_count : null,
    evaluatedUsers: typeof ev.evaluated_users === "number" ? ev.evaluated_users : null,
    evaluatedInteractions: typeof ev.evaluated_interactions === "number" ? ev.evaluated_interactions : null,
    unevaluableInteractions: typeof ev.unevaluable_interactions === "number" ? ev.unevaluable_interactions : null,
  };
}

function metricKey(name: "hit_rate" | "recall" | "ndcg", k: number): string {
  return `${name}_at_${k}`;
}

export default function AdminRecommendationPage() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("models");
  const [jobs, setJobs] = useState<TrainingJobRead[]>([]);
  const [extractions, setExtractions] = useState<DatasetExtractionRead[]>([]);
  const [models, setModels] = useState<RecommendationModelSummary[]>([]);
  const [activeDeployment, setActiveDeployment] = useState<ActiveDeploymentRead | null>(null);
  const [modelError, setModelError] = useState<string | null>(null);
  const [activatingVersion, setActivatingVersion] = useState<string | null>(null);
  const [deletingModelVersion, setDeletingModelVersion] = useState<string | null>(null);
  const [lookbackDays, setLookbackDays] = useState(180);
  const [extracting, setExtracting] = useState(false);
  const [deletingExtractionId, setDeletingExtractionId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [datasetId, setDatasetId] = useState("");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const refreshExtractions = useCallback(async () => {
    try {
      const rows = await adminService.listDatasetExtractions();
      setExtractions(rows);
      return rows;
    } catch (cause) {
      setError(errorMessage(cause));
      return [];
    }
  }, []);

  const refreshModels = useCallback(async () => {
    try {
      const [modelRows, active] = await Promise.all([
        adminService.listRecommendationModels(),
        adminService.getActiveRecommendationDeployment(),
      ]);
      setModels([...modelRows].sort((a, b) => b.computed_at.localeCompare(a.computed_at)));
      setActiveDeployment(active);
      setModelError(null);
    } catch (cause) {
      setModelError(errorMessage(cause));
    }
  }, []);

  const refreshAll = useCallback(
    async (silent = false) => {
      if (!silent) setRefreshing(true);
      try {
        const [rows] = await Promise.all([
          adminService.listTrainingJobs(),
          refreshExtractions(),
          refreshModels(),
        ]);
        setJobs(rows);
        setError(null);
        setSelectedId((current) => current ?? rows[0]?.job_id ?? null);
      } catch (cause) {
        setError(errorMessage(cause));
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [refreshExtractions, refreshModels],
  );

  useEffect(() => {
    void refreshAll(true);
  }, [refreshAll]);

  const hasActiveJob = jobs.some((job) => ACTIVE_STATUSES.has(job.status));
  const hasActiveExtraction = extractions.some((job) => ACTIVE_STATUSES.has(job.status));
  const isPolling = hasActiveJob || hasActiveExtraction;

  useEffect(() => {
    if (!isPolling) return;
    const timer = window.setInterval(() => void refreshAll(true), 3000);
    return () => window.clearInterval(timer);
  }, [isPolling, refreshAll]);

  const readyDatasets = useMemo(
    () => extractions.filter((item) => item.status === "succeeded"),
    [extractions],
  );

  const latestReadyDataset = readyDatasets[0] ?? null;

  const latestEvaluatedJob = useMemo(() => {
    if (activeDeployment) {
      const matchActive = jobs.find(
        (job) =>
          job.status === "succeeded" &&
          job.result?.model_version === activeDeployment.model_version &&
          job.result?.evaluation_status === "evaluated",
      );
      if (matchActive) return matchActive;
    }
    return jobs.find((job) => job.status === "succeeded" && job.result?.evaluation_status === "evaluated") ?? null;
  }, [jobs, activeDeployment]);

  const latestEval = useMemo(
    () => parseEvaluation(latestEvaluatedJob?.result ?? null),
    [latestEvaluatedJob],
  );

  const selectedJob = jobs.find((job) => job.job_id === selectedId) ?? jobs[0] ?? null;
  const selectedEval = useMemo(() => parseEvaluation(selectedJob?.result ?? null), [selectedJob]);

  async function submitExtraction(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setExtracting(true);
    try {
      const created = await adminService.createDatasetExtraction({ lookback_days: lookbackDays });
      setExtractions((current) => [created, ...current.filter((job) => job.job_id !== created.job_id)]);
      setNotice(`Đã xếp hàng trích xuất dataset trong ${lookbackDays} ngày gần nhất.`);
      void refreshAll(true);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setExtracting(false);
    }
  }

  async function deleteExtraction(job: DatasetExtractionRead) {
    const confirmed = window.confirm(
      `Bạn có chắc muốn xóa dataset ${shortId(job.dataset_id, 8, 6)} khỏi lịch sử trích xuất? Thao tác này cũng sẽ xóa snapshot dữ liệu lưu trữ tương ứng.`,
    );
    if (!confirmed) return;

    setError(null);
    setNotice(null);
    setDeletingExtractionId(job.job_id);
    try {
      await adminService.deleteDatasetExtraction(job.job_id);
      setExtractions((current) => current.filter((item) => item.job_id !== job.job_id));
      setDatasetId((current) => (current.trim() === job.dataset_id ? "" : current));
      setNotice(`Đã xóa lịch sử trích xuất dataset ${shortId(job.dataset_id, 8, 6)}.`);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setDeletingExtractionId(null);
    }
  }

  async function submitTraining(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setSubmitting(true);
    const payload: TrainingJobCreate = { dataset_id: datasetId.trim() };
    try {
      const created = await adminService.createTrainingJob(payload);
      setJobs((current) => [created, ...current.filter((job) => job.job_id !== created.job_id)]);
      setSelectedId(created.job_id);
      setDatasetId("");
      setActiveTab("jobs");
      setNotice(`Đã khởi chạy lượt huấn luyện ${shortId(created.job_id)}.`);
      void refreshAll(true);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setSubmitting(false);
    }
  }

  async function refreshSelected() {
    if (!selectedJob) return;
    try {
      const updated = await adminService.getTrainingJob(selectedJob.job_id);
      setJobs((current) =>
        [updated, ...current.filter((job) => job.job_id !== updated.job_id)].sort((left, right) =>
          right.created_at.localeCompare(left.created_at),
        ),
      );
      setError(null);
      if (TERMINAL_STATUSES.has(updated.status)) {
        void refreshModels();
      }
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  async function activateModel(modelVersion: string) {
    setError(null);
    setNotice(null);
    setActivatingVersion(modelVersion);
    try {
      const deployment = await adminService.activateRecommendationModel(modelVersion);
      setActiveDeployment(deployment);
      setNotice(`Đã kích hoạt mô hình ${deployment.model_version} làm phiên bản phục vụ chính.`);
      void refreshModels();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setActivatingVersion(null);
    }
  }

  async function deleteModel(modelVersion: string) {
    const confirmed = window.confirm(
      `Bạn có chắc muốn xóa mô hình ${modelVersion}? Artifact đã huấn luyện sẽ bị xóa vĩnh viễn và không thể khôi phục.`,
    );
    if (!confirmed) return;

    setError(null);
    setNotice(null);
    setDeletingModelVersion(modelVersion);
    try {
      await adminService.deleteRecommendationModel(modelVersion);
      setModels((current) => current.filter((item) => item.model_version !== modelVersion));
      setNotice(`Đã xóa mô hình ${modelVersion}.`);
      void refreshModels();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setDeletingModelVersion(null);
    }
  }

  const selectedModelVersion =
    selectedJob?.status === "succeeded" && typeof selectedJob.result?.model_version === "string"
      ? selectedJob.result.model_version
      : null;
  const selectedModelExists =
    selectedModelVersion !== null && models.some((model) => model.model_version === selectedModelVersion);

  const activeJobsCount = jobs.filter((job) => ACTIVE_STATUSES.has(job.status)).length;
  const succeededJobsCount = jobs.filter((job) => job.status === "succeeded").length;

  return (
    <div className="rec-page">
      <PageHeading
        eyebrow="RECOMMENDATION"
        title="Hệ thống Recommendation"
        description="Quản lý snapshot dữ liệu, huấn luyện mô hình Hybrid Item-to-Item, đánh giá baseline và triển khai production."
        action={
          <div className="rec-header-actions">
            {isPolling && (
              <span className="rec-live-indicator" role="status">
                <span className="rec-pulse-dot" />
                Tự đồng bộ mỗi 3s
              </span>
            )}
            <button
              type="button"
              className="rec-btn"
              onClick={() => void refreshAll(false)}
              disabled={refreshing}
            >
              <RefreshCw size={14} className={refreshing ? "rec-spin" : ""} />
              {refreshing ? "Đang tải…" : "Làm mới"}
            </button>
          </div>
        }
      />

      {error && (
        <div className="rec-banner error" role="alert">
          <span className="rec-banner-main">
            <AlertTriangle size={16} />
            <span>{error}</span>
          </span>
          <button type="button" className="rec-banner-close" onClick={() => setError(null)}>
            Đóng
          </button>
        </div>
      )}

      {notice && (
        <div className="rec-banner success" role="status">
          <span className="rec-banner-main">
            <CheckCircle2 size={16} />
            <span>{notice}</span>
          </span>
          <button type="button" className="rec-banner-close" onClick={() => setNotice(null)}>
            Đóng
          </button>
        </div>
      )}

      {/* KPI Summary Strip */}
      <div className="rec-kpi-grid">
        <div className="rec-kpi-card">
          <div className="rec-kpi-top">
            <span className="rec-kpi-label">MÔ HÌNH ĐANG PHỤC VỤ</span>
            <span className={`rec-kpi-icon ${activeDeployment ? "good" : "warn"}`}>
              <Cpu size={17} />
            </span>
          </div>
          <div className="rec-kpi-value" title={activeDeployment?.model_version ?? "Popularity Fallback"}>
            {activeDeployment ? shortId(activeDeployment.model_version, 14, 6) : "Popularity Fallback"}
          </div>
          <div className="rec-kpi-sub">
            {activeDeployment
              ? `Kích hoạt lúc ${dateLabel(activeDeployment.activated_at)}`
              : "Chưa kích hoạt model — đang dùng bán chạy"}
          </div>
        </div>

        <div className="rec-kpi-card">
          <div className="rec-kpi-top">
            <span className="rec-kpi-label">CHẤT LƯỢNG (NDCG / RECALL)</span>
            <span className="rec-kpi-icon">
              <BarChart3 size={17} />
            </span>
          </div>
          <div className="rec-kpi-value">
            {latestEval?.metrics
              ? `${formatPercent(latestEval.metrics[metricKey("ndcg", latestEval.k)])} / ${formatPercent(latestEval.metrics[metricKey("recall", latestEval.k)])}`
              : "Chưa đánh giá"}
          </div>
          <div className="rec-kpi-sub">
            {latestEval
              ? `Độ phủ catalog: ${formatPercent(latestEval.catalogCoverage)} · @${latestEval.k}`
              : "Cần lịch sử mua lặp lại để tính holdout"}
          </div>
        </div>

        <div className="rec-kpi-card">
          <div className="rec-kpi-top">
            <span className="rec-kpi-label">DATASET GẦN NHẤT</span>
            <span className="rec-kpi-icon">
              <Database size={17} />
            </span>
          </div>
          <div className="rec-kpi-value">
            {latestReadyDataset ? datasetCountsLabel(latestReadyDataset.result) : "Chưa có snapshot"}
          </div>
          <div className="rec-kpi-sub">
            {latestReadyDataset
              ? `Snapshot lúc ${dateLabel(datasetSnapshotAt(latestReadyDataset.result))}`
              : `${extractions.length} lượt trích xuất đã ghi nhận`}
          </div>
        </div>

        <div className="rec-kpi-card">
          <div className="rec-kpi-top">
            <span className="rec-kpi-label">TIẾN TRÌNH HUẤN LUYỆN</span>
            <span className="rec-kpi-icon">
              <Activity size={17} />
            </span>
          </div>
          <div className="rec-kpi-value">
            {activeJobsCount > 0 ? `${activeJobsCount} đang chạy` : `${models.length} mô hình`}
          </div>
          <div className="rec-kpi-sub">
            {succeededJobsCount} hoàn tất / {jobs.length} tổng lượt huấn luyện
          </div>
        </div>
      </div>

      {/* Segmented Tabs */}
      <nav className="rec-tabs" aria-label="Phân khu quản trị Recommendation">
        <button
          type="button"
          className={`rec-tab ${activeTab === "models" ? "active" : ""}`}
          onClick={() => setActiveTab("models")}
        >
          <Sparkles size={15} />
          Triển khai &amp; Mô hình
          <span className="rec-tab-count">{models.length}</span>
        </button>
        <button
          type="button"
          className={`rec-tab ${activeTab === "pipeline" ? "active" : ""}`}
          onClick={() => setActiveTab("pipeline")}
        >
          <Database size={15} />
          Dữ liệu &amp; Huấn luyện
          <span className="rec-tab-count">{extractions.length}</span>
        </button>
        <button
          type="button"
          className={`rec-tab ${activeTab === "jobs" ? "active" : ""}`}
          onClick={() => setActiveTab("jobs")}
        >
          <Layers size={15} />
          Nhật ký &amp; Đánh giá
          <span className="rec-tab-count">{jobs.length}</span>
          {hasActiveJob && <span className="rec-pulse-dot" />}
        </button>
      </nav>

      {/* TAB 1: MODELS & ACTIVE DEPLOYMENT */}
      {activeTab === "models" && (
        <>
          {modelError && (
            <div className="rec-banner warning" role="alert">
              <span className="rec-banner-main">
                <AlertTriangle size={16} />
                <span>{modelError}</span>
              </span>
            </div>
          )}

          {activeDeployment ? (
            <section className="rec-active-hero" aria-label="Mô hình đang phục vụ">
              <div className="rec-active-hero-top">
                <div>
                  <span className="rec-active-eyebrow">
                    <span className="rec-pulse-dot good" />
                    PRODUCTION DEPLOYMENT
                  </span>
                  <h3 className="rec-active-version">
                    <span>{activeDeployment.model_version}</span>
                    <StatusBadge status={activeDeployment.evaluation_status} />
                  </h3>
                </div>
                {activeDeployment.previous_model_version && (
                  <button
                    type="button"
                    className="rec-btn ghost-light"
                    disabled={activatingVersion !== null}
                    onClick={() => void activateModel(activeDeployment.previous_model_version!)}
                  >
                    <RotateCcw size={14} />
                    {activatingVersion === activeDeployment.previous_model_version
                      ? "Đang rollback…"
                      : `Rollback về ${shortId(activeDeployment.previous_model_version, 10, 6)}`}
                  </button>
                )}
              </div>
              <div className="rec-active-meta">
                <div className="rec-active-meta-item">
                  <span>Thời điểm kích hoạt</span>
                  <strong>{dateLabel(activeDeployment.activated_at)}</strong>
                </div>
                <div className="rec-active-meta-item">
                  <span>Phiên bản trước đó</span>
                  <code>{activeDeployment.previous_model_version ?? "Chưa có"}</code>
                </div>
                <div className="rec-active-meta-item">
                  <span>Chiến lược phục vụ</span>
                  <strong>Hybrid (Co-purchase + TF-IDF)</strong>
                </div>
              </div>
            </section>
          ) : (
            <section className="rec-active-hero empty" aria-label="Chưa có mô hình active">
              <div className="rec-active-hero-top">
                <div>
                  <span className="rec-active-eyebrow">POPULARITY FALLBACK</span>
                  <h3 className="rec-active-version">Chưa có mô hình cá nhân hóa nào được kích hoạt</h3>
                  <p style={{ margin: "6px 0 0", fontSize: 13 }}>
                    Storefront hiện tự động phục vụ danh sách sản phẩm bán chạy. Hãy trích xuất dataset, huấn luyện và kích hoạt 1 phiên bản bên dưới.
                  </p>
                </div>
                <button type="button" className="rec-btn primary" onClick={() => setActiveTab("pipeline")}>
                  <Play size={14} />
                  Đi tới Pipeline huấn luyện
                </button>
              </div>
            </section>
          )}

          <section className="rec-card">
            <div className="rec-card-head">
              <div>
                <h3>Model Registry</h3>
                <p>Danh sách toàn bộ artifact hợp lệ đã huấn luyện. Kích hoạt phiên bản bất kỳ để chuyển đổi nóng không cần khởi động lại dịch vụ.</p>
              </div>
            </div>
            {models.length === 0 ? (
              <div className="rec-empty-state">
                <strong>Chưa có model artifact trong registry</strong>
                <p>Chuyển sang tab “Dữ liệu &amp; Huấn luyện” để trích xuất snapshot và tạo mô hình đầu tiên.</p>
              </div>
            ) : (
              <div className="table-scroll">
                <table className="rec-table">
                  <thead>
                    <tr>
                      <th>Phiên bản mô hình</th>
                      <th>Dataset nguồn</th>
                      <th>Đánh giá offline</th>
                      <th>Thời điểm tạo</th>
                      <th>Trạng thái</th>
                      <th style={{ textAlign: "right" }}>Thao tác</th>
                    </tr>
                  </thead>
                  <tbody>
                    {models.map((model) => {
                      const isActive = activeDeployment?.model_version === model.model_version;
                      return (
                        <tr key={model.model_version} className={isActive ? "is-active-row" : ""}>
                          <td>
                            <CopyableId value={model.model_version} head={14} tail={6} />
                          </td>
                          <td>
                            <CopyableId value={model.dataset_id} head={8} tail={6} />
                          </td>
                          <td>
                            <StatusBadge status={model.evaluation_status} />
                          </td>
                          <td>{dateLabel(model.computed_at)}</td>
                          <td>
                            {isActive ? (
                              <StatusBadge status="active" showDot />
                            ) : (
                              <span className="muted">Sẵn sàng</span>
                            )}
                          </td>
                          <td style={{ textAlign: "right" }}>
                            <div className="rec-row-actions">
                              {!isActive && (
                                <button
                                  type="button"
                                  className="rec-btn primary sm"
                                  disabled={activatingVersion !== null || deletingModelVersion !== null}
                                  onClick={() => void activateModel(model.model_version)}
                                >
                                  {activatingVersion === model.model_version ? "Đang kích hoạt…" : "Kích hoạt"}
                                </button>
                              )}
                              <button
                                type="button"
                                className="rec-btn danger sm"
                                disabled={isActive || activatingVersion !== null || deletingModelVersion !== null}
                                title={
                                  isActive
                                    ? "Không thể xóa mô hình đang phục vụ"
                                    : "Xóa mô hình đã huấn luyện"
                                }
                                onClick={() => void deleteModel(model.model_version)}
                              >
                                <Trash2 size={13} />
                                {deletingModelVersion === model.model_version ? "Đang xóa…" : "Xóa"}
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      {/* TAB 2: DATASET EXTRACTION & TRAINING LAUNCH */}
      {activeTab === "pipeline" && (
        <>
          <div className="rec-pipeline-grid">
            <section className="rec-card">
              <span className="rec-step-badge">BƯỚC 1 · EXTRACT</span>
              <div className="rec-card-head">
                <div>
                  <h3>
                    <Database size={16} />
                    Trích xuất Dataset Snapshot
                  </h3>
                  <p>
                    Xuất đơn hàng <strong>DELIVERED</strong> (không chứa PII) và catalog hiện hành thành các batch Parquet nén zstd lên MinIO.
                  </p>
                </div>
              </div>
              <form className="workspace-form" onSubmit={submitExtraction}>
                <Field label="Khoảng dữ liệu gần nhất (ngày, 1–365)">
                  <input
                    type="number"
                    min={1}
                    max={365}
                    required
                    value={lookbackDays}
                    onChange={(event) => setLookbackDays(Number(event.target.value))}
                  />
                </Field>
                <div className="rec-presets" aria-label="Chọn nhanh số ngày">
                  {LOOKBACK_PRESETS.map((days) => (
                    <button
                      key={days}
                      type="button"
                      className={`rec-preset-btn ${lookbackDays === days ? "selected" : ""}`}
                      onClick={() => setLookbackDays(days)}
                    >
                      {days} ngày
                    </button>
                  ))}
                </div>
                <div>
                  <button className="rec-btn primary" type="submit" disabled={extracting}>
                    <Database size={14} />
                    {extracting ? "Đang gửi yêu cầu…" : "Trích xuất snapshot"}
                  </button>
                </div>
              </form>
            </section>

            <section className="rec-card">
              <span className="rec-step-badge">BƯỚC 2 · TRAIN &amp; EVALUATE</span>
              <div className="rec-card-head">
                <div>
                  <h3>
                    <Play size={16} />
                    Khởi chạy Huấn luyện
                  </h3>
                  <p>
                    Chạy worker đánh giá temporal split 80/20 (4 baseline) rồi refit mô hình Hybrid trên 100% đơn hàng đã giao.
                  </p>
                </div>
              </div>
              <form className="workspace-form" onSubmit={submitTraining}>
                {readyDatasets.length > 0 && (
                  <Field label="Chọn nhanh Dataset đã sẵn sàng">
                    <select
                      value={readyDatasets.some((d) => d.dataset_id === datasetId) ? datasetId : ""}
                      onChange={(event) => {
                        if (event.target.value) setDatasetId(event.target.value);
                      }}
                    >
                      <option value="">— Chọn snapshot từ danh sách —</option>
                      {readyDatasets.map((item) => (
                        <option key={item.job_id} value={item.dataset_id}>
                          {shortId(item.dataset_id, 8, 6)} · {datasetCountsLabel(item.result)} · {dateLabel(item.created_at)}
                        </option>
                      ))}
                    </select>
                  </Field>
                )}
                <Field label="Dataset ID">
                  <input
                    required
                    minLength={1}
                    maxLength={80}
                    pattern="[A-Za-z0-9][A-Za-z0-9._-]{0,79}"
                    title="Dùng chữ, số, dấu chấm, gạch dưới hoặc gạch ngang; ký tự đầu phải là chữ hoặc số."
                    value={datasetId}
                    onChange={(event) => setDatasetId(event.target.value)}
                    placeholder="Dán UUID hoặc chọn từ danh sách phía trên"
                  />
                </Field>
                <div>
                  <button className="rec-btn primary" type="submit" disabled={submitting || !datasetId.trim()}>
                    <Play size={14} />
                    {submitting ? "Đang gửi yêu cầu…" : "Bắt đầu huấn luyện"}
                  </button>
                </div>
              </form>
            </section>
          </div>

          <section className="rec-card">
            <div className="rec-card-head">
              <div>
                <h3>Lịch sử trích xuất Dataset</h3>
                <p>Theo dõi tiến trình export dữ liệu từ cơ sở dữ liệu marketplace sang dịch vụ Recommendation.</p>
              </div>
              {hasActiveExtraction && <StatusBadge status="running" showDot />}
            </div>
            {extractions.length === 0 ? (
              <div className="rec-empty-state">
                <strong>Chưa có dataset snapshot nào</strong>
                <p>Bấm “Trích xuất snapshot” ở Bước 1 để tạo bộ dữ liệu đầu tiên.</p>
              </div>
            ) : (
              <div className="table-scroll">
                <table className="rec-table">
                  <thead>
                    <tr>
                      <th>Dataset ID</th>
                      <th>Trạng thái</th>
                      <th>Khoảng ngày</th>
                      <th>Snapshot lúc</th>
                      <th>Quy mô dữ liệu</th>
                      <th style={{ textAlign: "right" }}>Thao tác</th>
                    </tr>
                  </thead>
                  <tbody>
                    {extractions.map((job) => (
                      <tr key={job.job_id}>
                        <td>
                          <CopyableId value={job.dataset_id} head={8} tail={6} />
                        </td>
                        <td>
                          <StatusBadge status={job.status} showDot={ACTIVE_STATUSES.has(job.status)} />
                        </td>
                        <td>{job.lookback_days} ngày</td>
                        <td>{dateLabel(datasetSnapshotAt(job.result) ?? job.created_at)}</td>
                        <td>{datasetCountsLabel(job.result)}</td>
                        <td style={{ textAlign: "right" }}>
                          <div className="rec-row-actions">
                            {job.status === "succeeded" && (
                              <button
                                type="button"
                                className="rec-btn sm"
                                disabled={deletingExtractionId === job.job_id}
                                onClick={() => setDatasetId(job.dataset_id)}
                              >
                                Chọn huấn luyện
                              </button>
                            )}
                            <button
                              type="button"
                              className="rec-btn danger sm"
                              disabled={ACTIVE_STATUSES.has(job.status) || deletingExtractionId !== null}
                              title={
                                ACTIVE_STATUSES.has(job.status)
                                  ? "Không thể xóa tiến trình đang chạy"
                                  : "Xóa lịch sử trích xuất dataset"
                              }
                              onClick={() => void deleteExtraction(job)}
                            >
                              <Trash2 size={13} />
                              {deletingExtractionId === job.job_id ? "Đang xóa…" : "Xóa"}
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {extractions
              .filter((job) => job.error)
              .map((job) => (
                <div className="rec-banner error" style={{ marginTop: 12 }} role="alert" key={job.job_id}>
                  <span className="rec-banner-main">
                    <AlertTriangle size={15} />
                    <span>
                      <strong>{shortId(job.dataset_id)}:</strong> {job.error}
                    </span>
                  </span>
                </div>
              ))}
          </section>
        </>
      )}

      {/* TAB 3: TRAINING JOBS & EVALUATION */}
      {activeTab === "jobs" && (
        <div className="rec-jobs-layout">
          <section className="rec-card" style={{ padding: 18 }}>
            <div className="rec-card-head" style={{ marginBottom: 12 }}>
              <div>
                <h3>Lượt huấn luyện</h3>
                <p>Chọn 1 job để xem đánh giá chi tiết.</p>
              </div>
            </div>
            {loading ? (
              <p className="muted" role="status">
                Đang tải danh sách job…
              </p>
            ) : jobs.length === 0 ? (
              <div className="rec-empty-state">
                <strong>Chưa có lượt huấn luyện</strong>
                <p>Tạo job mới ở tab “Dữ liệu &amp; Huấn luyện”.</p>
              </div>
            ) : (
              <div className="rec-job-list">
                {jobs.map((job) => {
                  const isSelected = selectedJob?.job_id === job.job_id;
                  const version = typeof job.result?.model_version === "string" ? job.result.model_version : null;
                  return (
                    <button
                      key={job.job_id}
                      type="button"
                      className={`rec-job-item ${isSelected ? "selected" : ""}`}
                      onClick={() => setSelectedId(job.job_id)}
                      aria-pressed={isSelected}
                    >
                      <div className="rec-job-item-top">
                        <code style={{ fontSize: 12, fontWeight: 700, color: "#1e293b" }}>
                          {shortId(job.job_id, 8, 4)}
                        </code>
                        <StatusBadge status={job.status} showDot={ACTIVE_STATUSES.has(job.status)} />
                      </div>
                      {version && (
                        <div style={{ fontSize: 11.5, color: "#35577f", fontWeight: 700 }}>
                          {shortId(version, 14, 6)}
                        </div>
                      )}
                      <div className="rec-job-item-meta">
                        <span>Dataset: {shortId(job.dataset_id, 6, 4)}</span>
                        <span>{dateLabel(job.created_at)}</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </section>

          <section className="rec-card" aria-live="polite">
            {!selectedJob ? (
              <div className="rec-empty-state">
                <strong>Chưa chọn lượt huấn luyện</strong>
                <p>Chọn một lượt ở cột bên trái để xem chỉ số đánh giá và nhật ký tiến trình.</p>
              </div>
            ) : (
              <>
                <div className="rec-card-head">
                  <div>
                    <h3>
                      Chi tiết lượt huấn luyện
                      <StatusBadge status={selectedJob.status} showDot={ACTIVE_STATUSES.has(selectedJob.status)} />
                    </h3>
                    <p>
                      Dataset: <CopyableId value={selectedJob.dataset_id} head={8} tail={6} /> · Thời lượng:{" "}
                      <strong>{durationLabel(selectedJob.started_at, selectedJob.finished_at)}</strong>
                    </p>
                  </div>
                  <div className="rec-header-actions">
                    {selectedModelExists &&
                      selectedModelVersion &&
                      activeDeployment?.model_version !== selectedModelVersion && (
                      <button
                        type="button"
                        className="rec-btn primary sm"
                        disabled={activatingVersion !== null || deletingModelVersion !== null}
                        onClick={() => void activateModel(selectedModelVersion)}
                      >
                        <Sparkles size={13} />
                        {activatingVersion === selectedModelVersion ? "Đang kích hoạt…" : "Kích hoạt model này"}
                      </button>
                    )}
                    <button type="button" className="rec-btn sm" onClick={() => void refreshSelected()}>
                      <RefreshCw size={13} />
                      Cập nhật
                    </button>
                  </div>
                </div>

                <div className="rec-eval-stats">
                  <div className="rec-eval-stat">
                    <span>Job ID</span>
                    <strong style={{ fontSize: 12.5 }}>{shortId(selectedJob.job_id, 8, 6)}</strong>
                  </div>
                  <div className="rec-eval-stat">
                    <span>Giai đoạn</span>
                    <strong style={{ fontSize: 13 }}>{statusMeta(selectedJob.stage).label}</strong>
                  </div>
                  <div className="rec-eval-stat">
                    <span>Bắt đầu</span>
                    <strong style={{ fontSize: 12 }}>{dateLabel(selectedJob.started_at)}</strong>
                  </div>
                  <div className="rec-eval-stat">
                    <span>Hoàn tất</span>
                    <strong style={{ fontSize: 12 }}>{dateLabel(selectedJob.finished_at)}</strong>
                  </div>
                </div>

                {selectedJob.error && (
                  <div className="rec-banner error" style={{ marginBottom: 16 }} role="alert">
                    <span className="rec-banner-main">
                      <AlertTriangle size={16} />
                      <span>{selectedJob.error}</span>
                    </span>
                  </div>
                )}

                {ACTIVE_STATUSES.has(selectedJob.status) && (
                  <div className="rec-banner warning" style={{ marginBottom: 16 }} role="status">
                    <span className="rec-banner-main">
                      <Clock size={16} />
                      <span>Worker đang xử lý pipeline huấn luyện &amp; đánh giá. Trạng thái sẽ tự động cập nhật.</span>
                    </span>
                  </div>
                )}

                {/* Evaluation Baseline Dashboard */}
                {TERMINAL_STATUSES.has(selectedJob.status) && selectedEval && (
                  <>
                    <div className="rec-divider" />
                    <div className="rec-card-head" style={{ marginBottom: 12 }}>
                      <div>
                        <h3>
                          <BarChart3 size={16} />
                          Kết quả đánh giá Offline (Temporal Split @{selectedEval.k})
                        </h3>
                        <p>
                          So sánh mô hình Hybrid với các baseline trên tập kiểm thử theo thời gian (không leakage).
                        </p>
                      </div>
                      {typeof selectedJob.result?.evaluation_status === "string" && (
                        <StatusBadge status={selectedJob.result.evaluation_status} />
                      )}
                    </div>

                    <div className="rec-eval-stats">
                      <div className="rec-eval-stat">
                        <span>Đơn Train / Test</span>
                        <strong>
                          {selectedEval.trainOrders ?? "—"} / {selectedEval.testOrders ?? "—"}
                        </strong>
                      </div>
                      <div className="rec-eval-stat">
                        <span>Users đánh giá</span>
                        <strong>{selectedEval.evaluatedUsers ?? 0}</strong>
                      </div>
                      <div className="rec-eval-stat">
                        <span>Tương tác đánh giá</span>
                        <strong>{selectedEval.evaluatedInteractions ?? 0}</strong>
                      </div>
                      <div className="rec-eval-stat">
                        <span>Catalog Coverage</span>
                        <strong>{formatPercent(selectedEval.catalogCoverage)}</strong>
                      </div>
                    </div>

                    {selectedEval.baselines ? (
                      <div className="table-scroll">
                        <table className="rec-table">
                          <thead>
                            <tr>
                              <th>Chiến lược</th>
                              <th>HitRate@{selectedEval.k}</th>
                              <th>Recall@{selectedEval.k}</th>
                              <th>NDCG@{selectedEval.k}</th>
                            </tr>
                          </thead>
                          <tbody>
                            {(() => {
                              const keys = [
                                ...BASELINE_ORDER.filter((name) => name in selectedEval.baselines!),
                                ...Object.keys(selectedEval.baselines!).filter((name) => !BASELINE_ORDER.includes(name)),
                              ];
                              const k = selectedEval.k;
                              const maxOf = (metric: "hit_rate" | "recall" | "ndcg") => {
                                const vals = keys
                                  .map((name) => selectedEval.baselines![name]?.[metricKey(metric, k)])
                                  .filter((v): v is number => typeof v === "number");
                                return vals.length ? Math.max(...vals) : 0;
                              };
                              const bestHit = maxOf("hit_rate");
                              const bestRecall = maxOf("recall");
                              const bestNdcg = maxOf("ndcg");

                              const renderMetric = (
                                val: number | null | undefined,
                                best: number,
                                isHybrid: boolean,
                              ) => {
                                const pct = typeof val === "number" ? Math.max(0, Math.min(100, val * 100)) : 0;
                                const isBest = typeof val === "number" && best > 0 && val >= best - 1e-9;
                                return (
                                  <div className="rec-metric-cell">
                                    <span className={`rec-metric-num ${isBest ? "best" : ""}`}>
                                      <span>{formatPercent(val)}</span>
                                    </span>
                                    <div className="rec-bar-track">
                                      <div
                                        className={`rec-bar-fill ${isBest ? "best" : isHybrid ? "hybrid" : ""}`}
                                        style={{ width: `${pct}%` }}
                                      />
                                    </div>
                                  </div>
                                );
                              };

                              return keys.map((name) => {
                                const row = selectedEval.baselines![name];
                                const isHybrid = name === "hybrid";
                                return (
                                  <tr key={name} className={isHybrid ? "is-active-row" : ""}>
                                    <td>
                                      <strong style={{ color: isHybrid ? "#1d4ed8" : "#1e293b" }}>
                                        {BASELINE_LABELS[name] ?? name}
                                      </strong>
                                    </td>
                                    <td>{renderMetric(row?.[metricKey("hit_rate", k)], bestHit, isHybrid)}</td>
                                    <td>{renderMetric(row?.[metricKey("recall", k)], bestRecall, isHybrid)}</td>
                                    <td>{renderMetric(row?.[metricKey("ndcg", k)], bestNdcg, isHybrid)}</td>
                                  </tr>
                                );
                              });
                            })()}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      selectedEval.metrics && (
                        <div className="rec-eval-stats" style={{ gridTemplateColumns: "repeat(3, minmax(0, 1fr))" }}>
                          <div className="rec-eval-stat">
                            <span>HitRate@{selectedEval.k}</span>
                            <strong>{formatPercent(selectedEval.metrics[metricKey("hit_rate", selectedEval.k)])}</strong>
                          </div>
                          <div className="rec-eval-stat">
                            <span>Recall@{selectedEval.k}</span>
                            <strong>{formatPercent(selectedEval.metrics[metricKey("recall", selectedEval.k)])}</strong>
                          </div>
                          <div className="rec-eval-stat">
                            <span>NDCG@{selectedEval.k}</span>
                            <strong>{formatPercent(selectedEval.metrics[metricKey("ndcg", selectedEval.k)])}</strong>
                          </div>
                        </div>
                      )
                    )}
                  </>
                )}

                <div className="rec-divider" />
                <div className="rec-card-head" style={{ marginBottom: 12 }}>
                  <div>
                    <h3>Nhật ký tiến trình</h3>
                  </div>
                </div>
                {selectedJob.events.length === 0 ? (
                  <p className="muted">Chưa có sự kiện nào được ghi nhận.</p>
                ) : (
                  <ol className="rec-timeline">
                    {selectedJob.events.map((item, index) => {
                      const tone = statusMeta(item.status ?? item.stage).tone;
                      return (
                        <li className="rec-timeline-item" key={`${item.at}-${index}`}>
                          <span className={`rec-timeline-dot ${tone}`} />
                          <div className="rec-timeline-head">
                            <strong>{statusMeta(item.stage).label}</strong>
                            {item.status && <StatusBadge status={item.status} />}
                            <span className="muted">{dateLabel(item.at)}</span>
                          </div>
                          {item.message && <span className="rec-timeline-msg">{item.message}</span>}
                        </li>
                      );
                    })}
                  </ol>
                )}

                {TERMINAL_STATUSES.has(selectedJob.status) && selectedJob.result && (
                  <details className="rec-raw-json">
                    <summary>Xem dữ liệu JSON gốc (dành cho kiểm tra kỹ thuật)</summary>
                    <pre>{JSON.stringify(selectedJob.result, null, 2)}</pre>
                  </details>
                )}
              </>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
