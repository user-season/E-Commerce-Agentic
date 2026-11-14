/**
 * Admin service – Quản trị viên điều hành hệ thống:
 * Dashboard, người dùng, gian hàng, duyệt người bán, kiểm duyệt sản phẩm, nhật ký.
 */
import { apiGet, apiPatch, apiPost } from "../client";
import { API_BASE_URL } from "../config";
import { tokenStore } from "../tokenStore";
import { throwIfNotOk } from "../errors";

export interface AdminDashboard {
  users: number;
  shops: number;
  products: number;
  orders: number;
  pending_products: number;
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
  action: string;
  entity_type: string;
  entity_id: string;
  metadata?: Record<string, unknown>;
  created_at?: string;
}

export interface TrainingJobCreate {
  dataset_id: string;
  max_features: number;
  k: number;
}

export interface TrainingJobEvent {
  stage: string;
  status: string;
  at: string;
  message?: string;
}

export interface TrainingJobRead {
  id: string;
  status: "queued" | "running" | "succeeded" | "failed";
  stage: string;
  dataset_id: string;
  max_features: number;
  k: number;
  result: Record<string, unknown> | null;
  error: string | null;
  events: TrainingJobEvent[];
  requested_by: string;
  created_at: string;
  started_at: string | null;
  heartbeat_at: string | null;
  finished_at: string | null;
}

export interface DatasetExtractionCreate {
  lookback_days: number;
}

export interface DatasetExtractionRead {
  id: string;
  requested_by: string;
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

const datasetExtractionsPath = "/admin/mlops/dataset-extractions";

export function createDatasetExtraction(payload: DatasetExtractionCreate): Promise<DatasetExtractionRead> {
  return apiPost<DatasetExtractionRead>(datasetExtractionsPath, payload);
}

export function listDatasetExtractions(page = 1, pageSize = 20): Promise<DatasetExtractionRead[]> {
  return apiGet<DatasetExtractionRead[]>(datasetExtractionsPath, { params: { page, page_size: pageSize } });
}

export function getDatasetExtraction(jobId: string): Promise<DatasetExtractionRead> {
  return apiGet<DatasetExtractionRead>(`${datasetExtractionsPath}/${jobId}`);
}

export async function downloadDatasetExtraction(jobId: string): Promise<void> {
  const token = tokenStore.get();
  const response = await fetch(
    `${API_BASE_URL.replace(/\/$/, "")}/${datasetExtractionsPath.replace(/^\//, "")}/${jobId}/download`,
    { headers: token ? { Authorization: `Bearer ${token}` } : {} },
  );
  await throwIfNotOk(response);
  const file = await response.blob();
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${jobId}.json`;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const trainingJobsPath = "/admin/mlops/training-jobs";

export function createTrainingJob(payload: TrainingJobCreate): Promise<TrainingJobRead> {
  return apiPost<TrainingJobRead>(trainingJobsPath, payload);
}

export function listTrainingJobs(page = 1, pageSize = 20): Promise<TrainingJobRead[]> {
  return apiGet<TrainingJobRead[]>(trainingJobsPath, { params: { page, page_size: pageSize } });
}

export function getTrainingJob(jobId: string): Promise<TrainingJobRead> {
  return apiGet<TrainingJobRead>(`${trainingJobsPath}/${jobId}`);
}

/** Lấy số liệu thống kê Dashboard Admin */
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

/** Lấy nhật ký kiểm toán hệ thống */
export async function listAuditLogs(): Promise<AuditLogRead[]> {
  return apiGet<AuditLogRead[]>("/admin/audit-logs");
}

export async function listOrders(page = 1, pageSize = 30): Promise<AdminOrderPage> {
  return apiGet<AdminOrderPage>("/admin/orders", { params: { page, page_size: pageSize } });
}
