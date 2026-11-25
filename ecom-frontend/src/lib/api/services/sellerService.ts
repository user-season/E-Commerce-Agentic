/**
 * Seller service – Nghiệp vụ người bán:
 * Nộp hồ sơ đăng ký gian hàng, quản lý gian hàng của tôi, xem đơn hàng gian hàng.
 */
import { apiGet, apiPatch, apiPost } from "../client";

export interface MessageRead {
  id: string;
  conversation_id: string;
  sender_id: string;
  sender_name: string;
  body: string;
  created_at: string;
}

export interface ConversationRead {
  id: string;
  shop_id: string;
  shop_name: string;
  customer_id: string;
  customer_name: string;
  customer_email: string;
  messages: MessageRead[];
}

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
  description?: string | null;
  is_on_vacation: boolean;
  status: string;
  created_at?: string;
}

export interface SellerOrderItemRead {
  id: string;
  product_id: string;
  product_name: string;
  sku_snapshot: string;
  attributes_snapshot: Record<string, string>;
  unit_price: number;
  quantity: number;
  total_amount: number;
}

export interface ShopOrderRead {
  id: string;
  order_id: string;
  shop_id: string;
  status: string;
  subtotal_amount: number;
  order_number: string;
  customer_name: string;
  customer_email: string;
  shipping_address: Record<string, unknown>;
  items: SellerOrderItemRead[];
}

export interface ShopOrderPage {
  items: ShopOrderRead[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export type SellerOrderStatus =
  | "PENDING"
  | "CONFIRMED"
  | "PROCESSING"
  | "SHIPPED"
  | "DELIVERED"
  | "CANCELLED";

export interface SellerDailyPointRead {
  date: string;
  revenue_delivered: number | string;
  revenue_in_progress: number | string;
  total_orders: number;
  delivered_orders: number;
  cancelled_orders: number;
}

export interface TopSellingProductRead {
  product_id: string;
  product_name: string;
  units_sold: number;
  revenue: number | string;
}

export interface LowRatedProductRead {
  product_id: string;
  product_name: string;
  average_rating: number;
  review_count: number;
}

export interface SellerAnalyticsRead {
  shop_id: string;
  shop_name: string;
  status: string;
  is_on_vacation: boolean;
  period_days: number;
  revenue_delivered: number | string;
  revenue_in_progress: number | string;
  previous_revenue_delivered: number | string;
  revenue_growth_pct: number | null;
  total_orders: number;
  previous_total_orders: number;
  orders_growth_pct: number | null;
  average_order_value: number | string;
  orders_by_status: Record<string, number>;
  cancellation_rate: number;
  products_by_status: Record<string, number>;
  low_stock_variant_count: number;
  average_rating: number;
  review_count: number;
  top_products: TopSellingProductRead[];
  lowest_rated_products: LowRatedProductRead[];
  daily_series: SellerDailyPointRead[];
}

export interface LowStockItemRead {
  product_id: string;
  product_name: string;
  product_status: string;
  variant_id: string;
  sku: string;
  attributes: Record<string, string>;
  price: number | string;
  quantity_on_hand: number;
  quantity_reserved: number;
  available_quantity: number;
}

export interface ShopOrderStatusRead {
  id: string;
  order_id: string;
  shop_id: string;
  status: string;
  subtotal_amount: number;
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
export async function updateShop(shopId: string, payload: Partial<Pick<ShopRead, "name" | "description" | "is_on_vacation">>): Promise<ShopRead> {
  return apiPatch<ShopRead>(`/seller/shops/${shopId}`, payload);
}

/** Lấy số liệu phân tích tổng quan của gian hàng theo khoảng thời gian */
export async function getShopAnalytics(
  shopId: string,
  days = 30,
  lowStockThreshold = 5,
): Promise<SellerAnalyticsRead> {
  return apiGet<SellerAnalyticsRead>(`/seller/shops/${shopId}/analytics`, {
    params: { days, low_stock_threshold: lowStockThreshold },
  });
}

/** Lấy danh sách biến thể sắp hết hàng của gian hàng */
export async function getShopLowStock(
  shopId: string,
  threshold = 5,
  limit = 10,
): Promise<LowStockItemRead[]> {
  return apiGet<LowStockItemRead[]>(`/seller/inventory/shops/${shopId}/low-stock`, {
    params: { threshold, limit },
  });
}

/** Lấy danh sách đơn hàng của gian hàng */
export async function getShopOrders(
  shopId: string,
  page = 1,
  pageSize = 20,
  status?: SellerOrderStatus,
): Promise<ShopOrderPage> {
  return apiGet<ShopOrderPage>(`/seller/shops/${shopId}/orders`, {
    params: { page, page_size: pageSize, ...(status ? { status } : {}) },
  });
}

/** Chuyển tiếp trạng thái đơn hàng gian hàng (Fulfillment transition) */
export async function advanceShopOrder(partId: string): Promise<ShopOrderStatusRead> {
  return apiPost<ShopOrderStatusRead>(`/seller/shop-orders/${partId}/advance`);
}

/** Hủy đơn thuộc gian hàng hiện tại khi đơn chưa được giao vận chuyển. */
export async function cancelShopOrder(partId: string): Promise<ShopOrderStatusRead> {
  return apiPost<ShopOrderStatusRead>(`/seller/shop-orders/${partId}/cancel`);
}

export async function getCustomerConversations(): Promise<ConversationRead[]> {
  return apiGet<ConversationRead[]>("/messages/conversations");
}

export async function getOrCreateConversation(shopId: string): Promise<ConversationRead> {
  return apiPost<ConversationRead>(`/shops/${shopId}/messages/conversations`);
}

export async function getSellerConversations(shopId: string, offset = 0): Promise<ConversationRead[]> {
  return apiGet<ConversationRead[]>(`/seller/shops/${shopId}/messages/conversations?limit=20&offset=${offset}`);
}

/** Latest bounded window, or the preceding history page in chronological order. */
export async function getConversationMessages(conversationId: string, before?: string): Promise<MessageRead[]> {
  const query = new URLSearchParams({ limit: "50" });
  if (before) query.set("before", before);
  return apiGet<MessageRead[]>(`/messages/conversations/${conversationId}/messages?${query}`);
}

export async function sendConversationMessage(conversationId: string, body: string): Promise<MessageRead> {
  return apiPost<MessageRead>(`/messages/conversations/${conversationId}/messages`, { body });
}
