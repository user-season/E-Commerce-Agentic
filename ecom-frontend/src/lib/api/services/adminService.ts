/**
 * Admin service – Quản trị viên điều hành hệ thống:
 * Dashboard, người dùng, gian hàng, duyệt người bán, kiểm duyệt sản phẩm, nhật ký.
 */
import { apiGet, apiPatch, apiPost } from "../client";

export interface AdminDashboard {
  users: number;
  shops: number;
  products: number;
  orders: number;
  pending_products: number;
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
