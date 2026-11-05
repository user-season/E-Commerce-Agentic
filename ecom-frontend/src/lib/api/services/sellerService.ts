/**
 * Seller service – Nghiệp vụ người bán:
 * Nộp hồ sơ đăng ký gian hàng, quản lý gian hàng của tôi, xem đơn hàng gian hàng.
 */
import { apiGet, apiPatch, apiPost } from "../client";

export interface SellerApplicationCreate {
  shop_name: string;
  slug: string;
  business_type: "individual" | "company";
}

export interface SellerApplicationRead extends SellerApplicationCreate {
  id: string;
  applicant_id: string;
  status: string;
  rejection_reason?: string | null;
  reviewed_at?: string | null;
  created_at?: string;
}

export interface ShopRead {
  id: string;
  owner_id: string;
  name: string;
  slug: string;
  description?: string;
  status: string;
  created_at?: string;
}

export interface ShopOrderRead {
  id: string;
  order_id: string;
  shop_id: string;
  status: string;
  shipping_fee: number;
  total_price: number;
  created_at?: string;
}

/** Nộp hồ sơ đăng ký mở gian hàng */
export async function applySeller(payload: SellerApplicationCreate): Promise<SellerApplicationRead> {
  return apiPost<SellerApplicationRead>("/seller-applications", payload);
}

/** Lấy danh sách hồ sơ đăng ký của người dùng hiện tại */
export async function getMyApplications(): Promise<SellerApplicationRead[]> {
  return apiGet<SellerApplicationRead[]>("/seller-applications/me");
}

/** Lấy danh sách gian hàng thuộc sở hữu của tôi */
export async function getMyShops(): Promise<ShopRead[]> {
  return apiGet<ShopRead[]>("/seller/shops");
}

/** Cập nhật thông tin gian hàng */
export async function updateShop(shopId: string, payload: Partial<Pick<ShopRead, "name" | "description">>): Promise<ShopRead> {
  return apiPatch<ShopRead>(`/seller/shops/${shopId}`, payload);
}

/** Lấy danh sách đơn hàng của gian hàng */
export async function getShopOrders(shopId: string): Promise<ShopOrderRead[]> {
  return apiGet<ShopOrderRead[]>(`/seller/shops/${shopId}/orders`);
}

/** Chuyển tiếp trạng thái đơn hàng gian hàng (Fulfillment transition) */
export async function advanceShopOrder(partId: string): Promise<ShopOrderRead> {
  return apiPost<ShopOrderRead>(`/seller/shop-orders/${partId}/advance`);
}
