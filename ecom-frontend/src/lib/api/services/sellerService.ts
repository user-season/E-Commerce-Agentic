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

/** Lấy danh sách đơn hàng của gian hàng */
export async function getShopOrders(shopId: string, page = 1, pageSize = 20): Promise<ShopOrderPage> {
  return apiGet<ShopOrderPage>(`/seller/shops/${shopId}/orders`, { params: { page, page_size: pageSize } });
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
