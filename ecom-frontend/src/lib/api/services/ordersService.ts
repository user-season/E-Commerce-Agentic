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
import { normalizeMoney, type MoneyInput } from '../../money';

// ─── Types khớp với backend schemas ─────────────────────────────────────────

export interface CheckoutQuoteRequest {
  address_id: string;
  payment_method: 'COD';
  cart_item_ids: string[];
}

export interface CheckoutRequest extends CheckoutQuoteRequest {
  expected_total: string;
  quote_token: string;
  idempotency_key: string;
}

export interface DirectCheckoutQuoteRequest {
  address_id: string;
  payment_method: 'COD';
  variant_id: string;
  quantity: number;
}

export interface DirectCheckoutRequest extends DirectCheckoutQuoteRequest {
  expected_total: string;
  quote_token: string;
  idempotency_key: string;
}

export interface CheckoutQuote {
  quote_token: string;
  subtotal_amount: number;
  shipping_amount: number;
  total_amount: number;
  shipping_policy: string;
  shops: Array<{ shop_id: string; subtotal_amount: number; shipping_amount: number; total_amount: number }>;
  lines: Array<{ cart_item_id: string; quantity: number; unit_price: number; total_amount: number }>;
}

export interface DirectCheckoutQuote {
  quote_token: string;
  subtotal_amount: number;
  shipping_amount: number;
  total_amount: number;
  shipping_policy: string;
  shops: Array<{ shop_id: string; subtotal_amount: number; shipping_amount: number; total_amount: number }>;
  line: { variant_id: string; quantity: number; unit_price: number; total_amount: number };
}

export async function quoteCheckout(payload: CheckoutQuoteRequest): Promise<CheckoutQuote> {
  type Amounts = { subtotal_amount: MoneyInput; shipping_amount: MoneyInput; total_amount: MoneyInput };
  const quote = await apiPost<Omit<CheckoutQuote, keyof Amounts | 'shops' | 'lines'> & Amounts & {
    shops: Array<Amounts & { shop_id: string }>;
    lines: Array<{ cart_item_id: string; quantity: number; unit_price: MoneyInput; total_amount: MoneyInput }>;
  }>('/checkout/quote', payload);
  const amounts = (value: Amounts) => ({ subtotal_amount: normalizeMoney(value.subtotal_amount),
    shipping_amount: normalizeMoney(value.shipping_amount), total_amount: normalizeMoney(value.total_amount) });
  return { ...quote, ...amounts(quote), shops: quote.shops.map((shop) => ({ ...shop, ...amounts(shop) })),
    lines: quote.lines.map((line) => ({ ...line, unit_price: normalizeMoney(line.unit_price), total_amount: normalizeMoney(line.total_amount) })) };
}

export async function quoteDirectCheckout(payload: DirectCheckoutQuoteRequest): Promise<DirectCheckoutQuote> {
  type Amounts = { subtotal_amount: MoneyInput; shipping_amount: MoneyInput; total_amount: MoneyInput };
  const quote = await apiPost<Omit<DirectCheckoutQuote, keyof Amounts | 'shops' | 'line'> & Amounts & {
    shops: Array<Amounts & { shop_id: string }>;
    line: { variant_id: string; quantity: number; unit_price: MoneyInput; total_amount: MoneyInput };
  }>('/checkout/direct/quote', payload);
  const amounts = (value: Amounts) => ({
    subtotal_amount: normalizeMoney(value.subtotal_amount),
    shipping_amount: normalizeMoney(value.shipping_amount),
    total_amount: normalizeMoney(value.total_amount),
  });
  return {
    ...quote,
    ...amounts(quote),
    shops: quote.shops.map((shop) => ({ ...shop, ...amounts(shop) })),
    line: {
      ...quote.line,
      unit_price: normalizeMoney(quote.line.unit_price),
      total_amount: normalizeMoney(quote.line.total_amount),
    },
  };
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

export interface OrderPage {
  items: OrderSummary[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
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
type OrderResponse = Omit<OrderRead, 'total_amount'> & { total_amount: MoneyInput };
type ShopOrderResponse = Omit<ShopOrderRead, 'subtotal_amount'> & { subtotal_amount: MoneyInput };
type OrderItemResponse = Omit<OrderItemRead, 'unit_price' | 'total_amount'> & { unit_price: MoneyInput; total_amount: MoneyInput };

export async function checkout(payload: CheckoutRequest): Promise<OrderRead> {
  const order = await apiPost<OrderResponse>("/checkout", payload);
  // A POST response already means the order exists. Keep its ID even if optional
  // response money is malformed; never turn a committed checkout into a retry prompt.
  let total = Number.NaN;
  try { total = normalizeMoney(order.total_amount); } catch { /* fetch order detail to recover display; preserve committed ID */ }
  return { ...order, total_amount: total };
}

/**
 * Đặt hàng trực tiếp từ trang sản phẩm (không cần đi qua giỏ hàng).
 */
export async function directCheckout(payload: DirectCheckoutRequest): Promise<OrderRead> {
  const order = await apiPost<OrderResponse>("/checkout/direct", payload);
  let total = Number.NaN;
  try { total = normalizeMoney(order.total_amount); } catch { /* preserve committed ID */ }
  return { ...order, total_amount: total };
}

/**
 * Lấy danh sách đơn hàng của user.
 */
export async function listOrders(page = 1, pageSize = 20): Promise<OrderPage> {
  const result = await apiGet<Omit<OrderPage, 'items'> & {
    items: Array<Omit<OrderSummary, 'total_amount'> & { total_amount: MoneyInput }>;
  }>("/orders", { params: { page, page_size: pageSize } });
  return {
    ...result,
    items: result.items.map((order) => ({ ...order, total_amount: normalizeMoney(order.total_amount) })),
  };
}

/**
 * Xem chi tiết một đơn hàng.
 */
export async function getOrder(orderId: string): Promise<OrderDetail> {
  const detail = await apiGet<Omit<OrderDetail, 'order' | 'shop_orders'> & {
    order: OrderResponse;
    shop_orders: Array<{ order: ShopOrderResponse; shop_name: string; items: OrderItemResponse[] }>;
  }>(`/orders/${orderId}`);
  return {
    ...detail,
    order: { ...detail.order, total_amount: normalizeMoney(detail.order.total_amount) },
    shop_orders: detail.shop_orders.map((part) => ({
      ...part,
      order: { ...part.order, subtotal_amount: normalizeMoney(part.order.subtotal_amount) },
      items: part.items.map((item) => ({ ...item, unit_price: normalizeMoney(item.unit_price), total_amount: normalizeMoney(item.total_amount) })),
    })),
  };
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
