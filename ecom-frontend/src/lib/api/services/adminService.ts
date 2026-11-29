/**
 * Admin service – Quản trị viên điều hành hệ thống:
 * Dashboard, người dùng, gian hàng, duyệt người bán, kiểm duyệt sản phẩm, nhật ký.
 */
import { apiDelete, apiDownloadBlob, apiGet, apiPatch, apiPost, apiPut } from "../client";
import { ApiError } from "../errors";

export interface SystemHealth {
  services: {
    id: string;
    label: string;
    status: "active" | "unavailable" | "unknown";
    latency_ms?: number | null;
  }[];
}

export interface AdminDashboard {
  users: number;
  shops: number;
  products: number;
  orders: number;
  pending_products: number;
  ai_turns_7d?: number;
  ai_conversations?: number;
  ai_error_rate_7d?: number;
}

export interface AdminOrderRead {
  id: string;
  order_number: string;
  customer_email: string;
  status: string;
  total_amount: number;
  created_at: string;
}

export interface AdminOrderPage {
  items: AdminOrderRead[];
  page: number;
  page_size: number;
  total: number;
}

export interface AdminUserRead {
  id: string;
  email: string;
  full_name: string;
  status: string;
}

export interface AdminShopRead {
  id: string;
  name: string;
  slug: string;
  status: string;
  owner_id: string;
}

export interface SellerApplicationRead {
  id: string;
  applicant_id: string;
  shop_name: string;
  slug: string;
  business_type: "individual" | "company";
  status: string;
  rejection_reason: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface ProductModerationItem {
  id: string;
  shop_id: string;
  name: string;
  slug: string;
  status: string;
}

export interface AuditLogRead {
  id: string;
  actor_id: string;
  actor_email: string | null;
  actor_name: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface AuditLogPage {
  items: AuditLogRead[];
  page: number;
  page_size: number;
  total: number;
  available_actions: string[];
  available_entity_types: string[];
}

export interface AuditLogQuery {
  page?: number;
  page_size?: number;
  action?: string;
  entity_type?: string;
  actor_search?: string;
  entity_id?: string;
  date_from?: string;
  date_to?: string;
}

export type AiModeFilter = "all" | "customer" | "seller";
export type AiStatusFilter = "all" | "ok" | "error";

export interface AiModeBreakdown {
  turns: number;
  ok_turns: number;
  error_turns: number;
  active_users: number;
}

export interface AiDailyPoint {
  date: string;
  total_turns: number;
  customer_turns: number;
  seller_turns: number;
  error_turns: number;
  avg_latency_ms: number;
  total_tokens: number;
}

export interface AiToolUsageItem {
  tool_name: string;
  call_count: number;
}

export interface AiErrorCountItem {
  error_type: string;
  count: number;
}

export interface AiModelPromptItem {
  model: string;
  prompt_version: string;
  turns: number;
  error_turns: number;
  avg_latency_ms: number;
  total_tokens: number;
}

export interface AdminAiOverview {
  days: number;
  mode: AiModeFilter;
  generated_at: string;
  total_turns: number;
  ok_turns: number;
  error_turns: number;
  error_rate: number;
  active_users: number;
  total_conversations: number;
  total_messages: number;
  avg_turns_per_conversation: number;
  latency_avg_ms: number;
  latency_p50_ms: number;
  latency_p95_ms: number;
  input_tokens: number;
  output_tokens: number;
  cached_tokens: number;
  cache_hit_rate: number;
  avg_tool_rounds: number;
  total_tool_calls: number;
  total_tool_errors: number;
  tool_error_rate: number;
  by_mode: Record<string, AiModeBreakdown>;
  daily_series: AiDailyPoint[];
  tool_usage: AiToolUsageItem[];
  errors_by_type: AiErrorCountItem[];
  by_model_prompt: AiModelPromptItem[];
}

export interface AdminAiTurnRead {
  id: string;
  trace_id: string;
  mode: "customer" | "seller";
  status: "ok" | "error";
  error_type: string | null;
  model: string;
  prompt_version: string;
  duration_ms: number;
  tool_rounds: number;
  tools_used: string[];
  tool_errors: number;
  input_tokens: number;
  output_tokens: number;
  cached_tokens: number;
  products_returned: number;
  shops_returned: number;
  created_at: string;
}

export interface AdminAiTurnPage {
  items: AdminAiTurnRead[];
  page: number;
  page_size: number;
  total: number;
  available_error_types: string[];
}

export interface AdminAiTurnsQuery {
  page?: number;
  page_size?: number;
  mode?: AiModeFilter;
  status?: AiStatusFilter;
  error_type?: string;
  date_from?: string;
  date_to?: string;
}

export interface TrainingJobCreate {
  dataset_id: string;
}

export interface TrainingJobEvent {
  stage: string;
  status?: string;
  at: string;
  message?: string;
}

export interface RecommendationModelSummary {
  model_version: string;
  dataset_id: string;
  computed_at: string;
  artifact_schema_version: number;
  evaluation_status: string;
}

export interface ActiveDeploymentRead {
  model_version: string;
  previous_model_version: string | null;
  activated_at: string | null;
  evaluation_status: string;
}

export interface TrainingJobRead {
  job_id: string;
  status: "queued" | "running" | "succeeded" | "failed";
  stage: string;
  dataset_id: string;
  result: Record<string, unknown> | null;
  error: string | null;
  events: TrainingJobEvent[];
  created_at: string;
  started_at: string | null;
  heartbeat_at: string | null;
  finished_at: string | null;
}

export interface DatasetExtractionCreate {
  lookback_days: number;
}

export interface DatasetExtractionRead {
  job_id: string;
  dataset_id: string;
  lookback_days: number;
  status: "queued" | "running" | "succeeded" | "failed";
  stage: string;
  result: Record<string, unknown> | null;
  error: string | null;
  events: TrainingJobEvent[];
  created_at: string;
  started_at: string | null;
  heartbeat_at: string | null;
  finished_at: string | null;
}

const datasetExtractionsPath = "/admin/recommendation/dataset-extractions";

export function createDatasetExtraction(payload: DatasetExtractionCreate): Promise<DatasetExtractionRead> {
  return apiPost<DatasetExtractionRead>(datasetExtractionsPath, payload);
}

export function listDatasetExtractions(limit = 50): Promise<DatasetExtractionRead[]> {
  return apiGet<DatasetExtractionRead[]>(datasetExtractionsPath, { params: { limit } });
}

export function getDatasetExtraction(jobId: string): Promise<DatasetExtractionRead> {
  return apiGet<DatasetExtractionRead>(`${datasetExtractionsPath}/${jobId}`);
}

export function deleteDatasetExtraction(jobId: string): Promise<void> {
  return apiDelete(`${datasetExtractionsPath}/${jobId}`);
}

const trainingJobsPath = "/admin/recommendation/training-jobs";

export function createTrainingJob(payload: TrainingJobCreate): Promise<TrainingJobRead> {
  return apiPost<TrainingJobRead>(trainingJobsPath, payload);
}

export function listTrainingJobs(limit = 50): Promise<TrainingJobRead[]> {
  return apiGet<TrainingJobRead[]>(trainingJobsPath, { params: { limit } });
}

export function getTrainingJob(jobId: string): Promise<TrainingJobRead> {
  return apiGet<TrainingJobRead>(`${trainingJobsPath}/${jobId}`);
}

export function listRecommendationModels(): Promise<RecommendationModelSummary[]> {
  return apiGet<RecommendationModelSummary[]>("/admin/recommendation/models");
}

export function getRecommendationModel(modelVersion: string): Promise<RecommendationModelSummary> {
  return apiGet<RecommendationModelSummary>(
    `/admin/recommendation/models/${encodeURIComponent(modelVersion)}`,
  );
}

export function deleteRecommendationModel(modelVersion: string): Promise<void> {
  return apiDelete(`/admin/recommendation/models/${encodeURIComponent(modelVersion)}`);
}

export async function getActiveRecommendationDeployment(): Promise<ActiveDeploymentRead | null> {
  try {
    return await apiGet<ActiveDeploymentRead>("/admin/recommendation/deployments/active");
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

export function activateRecommendationModel(modelVersion: string): Promise<ActiveDeploymentRead> {
  return apiPut<ActiveDeploymentRead>("/admin/recommendation/deployments/active", {
    model_version: modelVersion,
  });
}

/** Lấy số liệu thống kê Dashboard Admin */
export function getSystemHealth(): Promise<SystemHealth> {
  return apiGet<SystemHealth>("/admin/system/health");
}

export async function getDashboard(): Promise<AdminDashboard> {
  return apiGet<AdminDashboard>("/admin/dashboard");
}

/** Lấy danh sách tài khoản người dùng từ DB */
export async function listUsers(page = 1, pageSize = 50): Promise<AdminUserRead[]> {
  return apiGet<AdminUserRead[]>("/admin/users", { params: { page, page_size: pageSize } });
}

/** Cập nhật trạng thái người dùng (active / suspended), bắt buộc có lý do để ghi nhật ký. */
export async function updateUserStatus(userId: string, status: "active" | "suspended", reason: string): Promise<void> {
  return apiPatch(`/admin/users/${userId}/status`, { status, reason });
}

/** Lấy danh sách gian hàng trong hệ thống */
export async function listShops(page = 1, pageSize = 50): Promise<AdminShopRead[]> {
  return apiGet<AdminShopRead[]>("/admin/shops", { params: { page, page_size: pageSize } });
}

/** Lấy danh sách đơn xin mở gian hàng đang chờ duyệt */
export async function listPendingSellerApplications(): Promise<SellerApplicationRead[]> {
  return apiGet<SellerApplicationRead[]>("/admin/seller-applications");
}

/** Duyệt đơn xin mở gian hàng */
export async function approveSellerApplication(applicationId: string): Promise<AdminShopRead> {
  return apiPost<AdminShopRead>(`/admin/seller-applications/${applicationId}/approve`);
}

/** Từ chối đơn xin mở gian hàng kèm lý do */
export async function rejectSellerApplication(applicationId: string, reason: string): Promise<SellerApplicationRead> {
  return apiPost<SellerApplicationRead>(`/admin/seller-applications/${applicationId}/reject`, { reason });
}

/** Lấy danh sách sản phẩm chờ kiểm duyệt */
export async function listPendingProducts(): Promise<ProductModerationItem[]> {
  return apiGet<ProductModerationItem[]>("/admin/products/pending");
}

/** Phê duyệt hoặc từ chối sản phẩm */
export async function moderateProduct(productId: string, decision: "approved" | "rejected", reason?: string): Promise<void> {
  return apiPost(`/admin/products/${productId}/moderate`, { decision, reason });
}

/** Lấy nhật ký kiểm toán hệ thống có lọc và phân trang */
export async function listAuditLogs(query: AuditLogQuery = {}): Promise<AuditLogPage> {
  return apiGet<AuditLogPage>("/admin/audit-logs", {
    params: {
      page: query.page ?? 1,
      page_size: query.page_size ?? 30,
      action: query.action || undefined,
      entity_type: query.entity_type || undefined,
      actor_search: query.actor_search || undefined,
      entity_id: query.entity_id || undefined,
      date_from: query.date_from || undefined,
      date_to: query.date_to || undefined,
    },
  });
}

/** Xuất nhật ký kiểm toán ra file CSV (có ghi nhận audit.exported) */
export async function exportAuditLogsCsv(query: Omit<AuditLogQuery, "page" | "page_size"> = {}): Promise<Blob> {
  return apiDownloadBlob("/admin/audit-logs/export", {
    params: {
      action: query.action || undefined,
      entity_type: query.entity_type || undefined,
      actor_search: query.actor_search || undefined,
      entity_id: query.entity_id || undefined,
      date_from: query.date_from || undefined,
      date_to: query.date_to || undefined,
    },
  });
}

/** Lấy thống kê tổng quan lượt hỏi & hiệu năng AI Assistant (chỉ số liệu, không xem nội dung chat) */
export async function getAiOverview(days: 1 | 7 | 30 | 90 = 7, mode: AiModeFilter = "all"): Promise<AdminAiOverview> {
  return apiGet<AdminAiOverview>("/admin/ai/overview", { params: { days, mode } });
}

/** Lấy danh sách telemetry từng lượt gọi AI (chỉ số liệu vận hành) */
export async function listAiTurns(query: AdminAiTurnsQuery = {}): Promise<AdminAiTurnPage> {
  return apiGet<AdminAiTurnPage>("/admin/ai/turns", {
    params: {
      page: query.page ?? 1,
      page_size: query.page_size ?? 30,
      mode: query.mode ?? "all",
      status: query.status ?? "all",
      error_type: query.error_type || undefined,
      date_from: query.date_from || undefined,
      date_to: query.date_to || undefined,
    },
  });
}

export async function listOrders(page = 1, pageSize = 30): Promise<AdminOrderPage> {
  return apiGet<AdminOrderPage>("/admin/orders", { params: { page, page_size: pageSize } });
}
