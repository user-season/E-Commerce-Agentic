import type { CheckoutRequest, OrderRead } from '../../../lib/api/services/ordersService';

/** Once POST returned an order, later sync errors never become checkout failures. */
export async function submitCheckout(payload: CheckoutRequest, dependencies: {
  checkout: (request: CheckoutRequest) => Promise<OrderRead>;
  refreshCart: () => Promise<void>;
  clearSelection: () => void;
  openOrder: (id: string) => void;
  warn: (message: string) => void;
}) {
  const order = await dependencies.checkout(payload);
  try { dependencies.clearSelection(); } catch { /* The durable order is authoritative. */ }
  dependencies.openOrder(order.id);
  try { await dependencies.refreshCart(); }
  catch { dependencies.warn('Đơn hàng đã tạo thành công. Chưa đồng bộ được giỏ; vui lòng tải lại giỏ hàng.'); }
  return order;
}
