/**
 * Orders service – đặt hàng, xem lịch sử đơn hàng, hủy / xác nhận.
 * Tương ứng backend:
 *   POST /checkout
 *   GET  /orders
 *   GET  /orders/:id
 *   POST /orders/shop-orders/:id/cancel
 *   POST /orders/shop-orders/:id/received
 */
import { apiGet, apiPost } from "../client";

// ─── Types khớp với backend schemas ─────────────────────────────────────────

export interface CheckoutRequest {
  address_id: string;
  payment_method?: 'COD';
  /** Omitted for the full cart; when present, checkout only these cart line IDs. */
  cart_item_ids?: string[];
}

export interface OrderRead {
  id: string;
  order_number: string;
  status: string;
  total_amount: number;
}

export interface OrderItemSummary {
  product_id: string;
  product_name: string;
  sku_snapshot: string;
  quantity: number;
  shop_id: string;
  shop_name: string;
}

export interface OrderSummary extends OrderRead {
  items: OrderItemSummary[];
}

export interface ShopOrderRead {
  id: string;
  order_id: string;
  shop_id: string;
  status: string;
  subtotal_amount: number;
}

export interface OrderItemRead {
  id: string;
  product_id: string;
  product_name: string;
  sku_snapshot: string;
  attributes_snapshot: Record<string, string>;
  unit_price: number;
  quantity: number;
  total_amount: number;
}

export interface ShopOrderDetail {
  order: ShopOrderRead;
  shop_name: string;
  items: OrderItemRead[];
}

export interface OrderDetail {
  order: OrderRead;
  shop_orders: ShopOrderDetail[];
  shipping_address: Record<string, unknown>;
}

// ─── Service functions ───────────────────────────────────────────────────────

/**
 * Đặt hàng từ giỏ hàng hiện tại.
 */
export async function checkout(payload: CheckoutRequest): Promise<OrderRead> {
  return apiPost<OrderRead>("/checkout", payload);
}

/**
 * Lấy danh sách đơn hàng của user.
 */
export async function listOrders(): Promise<OrderSummary[]> {
  return apiGet<OrderSummary[]>("/orders");
}

/**
 * Xem chi tiết một đơn hàng.
 */
export async function getOrder(orderId: string): Promise<OrderDetail> {
  return apiGet<OrderDetail>(`/orders/${orderId}`);
}

/**
 * Hủy một shop-order (phần đơn theo cửa hàng).
 */
export async function cancelShopOrder(partId: string): Promise<ShopOrderRead> {
  return apiPost<ShopOrderRead>(`/orders/shop-orders/${partId}/cancel`);
}

/**
 * Xác nhận đã nhận hàng.
 */
export async function confirmReceived(partId: string): Promise<ShopOrderRead> {
  return apiPost<ShopOrderRead>(`/orders/shop-orders/${partId}/received`);
}
