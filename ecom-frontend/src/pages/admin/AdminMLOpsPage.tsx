import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError, adminService, type DatasetExtractionRead, type TrainingJobCreate, type TrainingJobRead } from "../../lib/api";
import { Field, PageHeading, Pill } from "../../features/marketplace/components/WorkspaceLayout";

const ACTIVE_STATUSES = new Set(["queued", "running"]);
const TERMINAL_STATUSES = new Set(["succeeded", "failed"]);

function dateLabel(value: string | null): string {
  return value ? new Date(value).toLocaleString("vi-VN") : "—";
}

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Không thể kết nối API quản trị MLOps.";
}

export default function AdminMLOpsPage() {
  const [jobs, setJobs] = useState<TrainingJobRead[]>([]);
  const [extractions, setExtractions] = useState<DatasetExtractionRead[]>([]);
  const [lookbackDays, setLookbackDays] = useState(180);
  const [extracting, setExtracting] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [datasetId, setDatasetId] = useState("");
  const [maxFeatures, setMaxFeatures] = useState(30000);
  const [k, setK] = useState(10);
  const [loading, setLoading] = useState(true);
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

  const refreshJobs = useCallback(async () => {
    try {
      const [rows] = await Promise.all([adminService.listTrainingJobs(), refreshExtractions()]);
      setJobs(rows);
      setError(null);
      setSelectedId((current) => current ?? rows[0]?.id ?? null);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }, [refreshExtractions]);

  useEffect(() => {
    void refreshJobs();
  }, [refreshJobs]);

  const hasActiveJob = jobs.some((job) => ACTIVE_STATUSES.has(job.status));
  const hasActiveExtraction = extractions.some((job) => ACTIVE_STATUSES.has(job.status));
  useEffect(() => {
    if (!hasActiveJob && !hasActiveExtraction) return;
    const timer = window.setInterval(() => void refreshJobs(), 3000);
    return () => window.clearInterval(timer);
  }, [hasActiveJob, hasActiveExtraction, refreshJobs]);

  const selectedJob = jobs.find((job) => job.id === selectedId) ?? null;

  async function submitExtraction(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setExtracting(true);
    try {
      const created = await adminService.createDatasetExtraction({ lookback_days: lookbackDays });
      setExtractions((current) => [created, ...current.filter((job) => job.id !== created.id)]);
      setNotice(`Đã xếp hàng trích xuất dataset ${created.dataset_id}.`);
      void refreshJobs();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setExtracting(false);
    }
  }

  async function submitTraining(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setSubmitting(true);
    const payload: TrainingJobCreate = { dataset_id: datasetId.trim(), max_features: maxFeatures, k };
    try {
      const created = await adminService.createTrainingJob(payload);
      setJobs((current) => [created, ...current.filter((job) => job.id !== created.id)]);
      setSelectedId(created.id);
      setDatasetId("");
      setNotice(`Đã tạo lượt huấn luyện ${created.id}.`);
      void refreshJobs();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setSubmitting(false);
    }
  }

  async function refreshSelected() {
    if (!selectedId) return;
    try {
      const updated = await adminService.getTrainingJob(selectedId);
      setJobs((current) => [updated, ...current.filter((job) => job.id !== updated.id)]
        .sort((left, right) => right.created_at.localeCompare(left.created_at)));
      setError(null);
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="ML OPS"
        title="Mô hình & huấn luyện"
        description="Khởi chạy pipeline recommendation và theo dõi trạng thái được lưu từ worker."
        action={<button type="button" className="btn" onClick={() => void refreshJobs()}>Làm mới</button>}
      />
      {error && <div className="workspace-note" role="alert">{error}</div>}
      {notice && <div className="workspace-card" role="status"><p>{notice}</p></div>}

      <section className="workspace-card">
        <h3>Trích xuất dữ liệu huấn luyện</h3>
        <p>Tạo snapshot nhất quán từ cơ sở dữ liệu marketplace. Tiến trình chạy ở worker; nguồn dữ liệu phải được cấu hình bằng tài khoản chỉ đọc.</p>
        <form className="workspace-form" onSubmit={submitExtraction}>
          <Field label="Khoảng dữ liệu gần nhất (ngày, 1–365)">
            <input type="number" min={1} max={365} required value={lookbackDays} onChange={(event) => setLookbackDays(Number(event.target.value))} />
          </Field>
          <button className="btn" type="submit" disabled={extracting}>
            {extracting ? "Đang gửi yêu cầu…" : "Trích xuất snapshot"}
          </button>
        </form>
      </section>

      <section className="workspace-card">
        <div className="workspace-row">
          <h3>Lịch sử dataset</h3>
          {hasActiveExtraction && <span className="muted">Tự làm mới mỗi 3 giây khi đang hoạt động</span>}
        </div>
        {extractions.length === 0 ? <p>Chưa có dataset được trích xuất.</p> : (
          <div className="table-scroll">
            <table className="workspace-table">
              <thead><tr><th>Dataset ID</th><th>Trạng thái</th><th>Giai đoạn</th><th>Khoảng ngày</th><th>Tạo lúc</th><th>Snapshot</th><th>Số bản ghi</th><th></th></tr></thead>
              <tbody>{extractions.map((job) => (
                <tr key={job.id}>
                  <td><code>{job.dataset_id}</code></td>
                  <td><Pill status={job.status} /></td>
                  <td>{job.stage}</td>
                  <td>{job.lookback_days}</td>
                  <td><small>{dateLabel(job.created_at)}</small></td>
                  <td><small>{typeof job.result?.captured_at === "string" ? dateLabel(job.result.captured_at) : "—"}</small></td>
                  <td><small>{typeof job.result?.product_count === "number" ? `${job.result.product_count} SP · ${job.result.interaction_count ?? 0} tương tác` : "—"}</small></td>
                  <td>{job.status === "succeeded" && <>
                    <button type="button" onClick={() => setDatasetId(job.dataset_id)}>Dùng huấn luyện</button>
                    <button type="button" onClick={() => void adminService.downloadDatasetExtraction(job.id).catch((cause) => setError(errorMessage(cause)))}>Tải JSON</button>
                  </>}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
        {extractions.filter((job) => job.error).map((job) => <div className="workspace-note" role="alert" key={job.id}>{job.dataset_id}: {job.error}</div>)}
      </section>

      <section className="workspace-card">
        <h3>Khởi chạy huấn luyện</h3>
        <p>Yêu cầu dùng dataset snapshot đã có trên máy worker. Mỗi thời điểm chỉ cho phép một job chạy hoặc chờ.</p>
        <p>Yêu cầu dùng dataset snapshot đã có trên máy worker. Mỗi thời điểm chỉ cho phép một job chạy hoặc chờ.</p>
        <form className="workspace-form" onSubmit={submitTraining}>
          <Field label="Dataset ID">
            <input
              required
              minLength={1}
              maxLength={80}
              pattern="[A-Za-z0-9][A-Za-z0-9._-]{0,79}"
              title="Dùng chữ, số, dấu chấm, gạch dưới hoặc gạch ngang; ký tự đầu phải là chữ hoặc số."
              value={datasetId}
              onChange={(event) => setDatasetId(event.target.value)}
              placeholder="snapshot-001"
            />
          </Field>
          <div className="form-two">
            <Field label="Giới hạn đặc trưng (100–1.000.000)">
              <input type="number" min={100} max={1000000} required value={maxFeatures} onChange={(event) => setMaxFeatures(Number(event.target.value))} />
            </Field>
            <Field label="Top-K (1–100)">
              <input type="number" min={1} max={100} required value={k} onChange={(event) => setK(Number(event.target.value))} />
            </Field>
          </div>
          <button className="btn" type="submit" disabled={submitting || !datasetId.trim()}>
            {submitting ? "Đang gửi yêu cầu…" : "Bắt đầu huấn luyện"}
          </button>
        </form>
      </section>

      <section className="workspace-card">
        <div className="workspace-row">
          <h3>Lượt huấn luyện</h3>
          {hasActiveJob && <span className="muted">Tự làm mới mỗi 3 giây khi đang hoạt động</span>}
        </div>
        {loading ? <p role="status">Đang tải danh sách job…</p> : jobs.length === 0 ? (
          <p>Chưa có lượt huấn luyện. Tạo job đầu tiên bằng biểu mẫu phía trên.</p>
        ) : (
          <div className="table-scroll">
            <table className="workspace-table">
              <thead><tr><th>Job ID</th><th>Dataset</th><th>Trạng thái</th><th>Giai đoạn</th><th>Tạo lúc</th></tr></thead>
              <tbody>{jobs.map((job) => (
                <tr key={job.id}>
                  <td><button type="button" onClick={() => setSelectedId(job.id)} aria-pressed={selectedId === job.id}>{job.id.slice(0, 12)}…</button></td>
                  <td>{job.dataset_id}</td>
                  <td><Pill status={job.status} /></td>
                  <td>{job.stage}</td>
                  <td><small>{dateLabel(job.created_at)}</small></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </section>

      {selectedJob && (
        <section className="workspace-card" aria-live="polite">
          <div className="workspace-row">
            <h3>Chi tiết job</h3>
            <button type="button" onClick={() => void refreshSelected()}>Tải trạng thái</button>
          </div>
          <div className="workspace-row"><span>ID</span><code>{selectedJob.id}</code></div>
          <div className="workspace-row"><span>Trạng thái</span><Pill status={selectedJob.status} /></div>
          <div className="workspace-row"><span>Giai đoạn hiện tại</span><strong>{selectedJob.stage}</strong></div>
          <div className="workspace-row"><span>Dataset / cấu hình</span><span>{selectedJob.dataset_id} · max_features {selectedJob.max_features} · k {selectedJob.k}</span></div>
          <div className="workspace-row"><span>Bắt đầu / kết thúc</span><span>{dateLabel(selectedJob.started_at)} / {dateLabel(selectedJob.finished_at)}</span></div>
          {ACTIVE_STATUSES.has(selectedJob.status) && <p role="status">Pipeline đang chạy. Tiến độ hiện được báo theo giai đoạn; API chưa cung cấp phần trăm hoàn thành.</p>}
          {TERMINAL_STATUSES.has(selectedJob.status) && selectedJob.result && (
            <div><h3>Kết quả</h3><pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{JSON.stringify(selectedJob.result, null, 2)}</pre></div>
          )}
          {selectedJob.error && <div className="workspace-note" role="alert">{selectedJob.error}</div>}
          <div><h3>Sự kiện tiến trình</h3>
            {selectedJob.events.length === 0 ? <p>Chưa có sự kiện.</p> : <ol>
              {selectedJob.events.map((item, index) => <li key={`${item.at}-${index}`}>
                <strong>{item.stage}</strong> · {item.status} · {dateLabel(item.at)}{item.message ? ` — ${item.message}` : ""}
              </li>)}
            </ol>}
          </div>
        </section>
      )}
      <div className="workspace-note">MLflow UI embedding chưa được bật: backend hiện cung cấp tracking URI cho worker, nhưng chưa có cấu hình UI endpoint có xác thực an toàn. Kết quả theo dõi được đọc từ job API.</div>
    </>
  );
}
