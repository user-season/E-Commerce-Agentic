import { useState } from "react";
import { ArrowRight, CheckCircle2, PackagePlus, ShoppingBag, TriangleAlert } from "lucide-react";
import { Link } from "react-router";
import type { LowStockItemRead, ShopOrderRead } from "../../../lib/api";
import { vnd } from "../../../data/store";

interface SellerActionPanelsProps {
  shopActive: boolean;
  pendingOrders: ShopOrderRead[];
  pendingOrdersTotal: number;
  pendingOrdersError: string | null;
  lowStock: LowStockItemRead[];
  lowStockError: string | null;
  loading: boolean;
  workingOrderId: string | null;
  workingVariantId: string | null;
  onConfirmOrder: (orderId: string, orderNumber: string) => Promise<void>;
  onRestockVariant: (variantId: string, sku: string, delta: number) => Promise<void>;
}

export function SellerActionPanels({
  shopActive,
  pendingOrders,
  pendingOrdersTotal,
  pendingOrdersError,
  lowStock,
  lowStockError,
  loading,
  workingOrderId,
  workingVariantId,
  onConfirmOrder,
  onRestockVariant,
}: SellerActionPanelsProps) {
  const [restockQty, setRestockQty] = useState<Record<string, string>>({});

  return (
    <div className="sd-grid-2">
      <section className="sd-panel" aria-label="Đơn hàng chờ xác nhận">
        <div className="sd-panel-head">
          <div className="sd-panel-title-row">
            <span className="sd-panel-icon amber">
              <ShoppingBag size={16} />
            </span>
            <div>
              <h3>Đơn chờ xác nhận</h3>
              <p className="sd-panel-sub">
                {pendingOrdersTotal > 0
                  ? `${pendingOrdersTotal} đơn đang chờ bạn xác nhận`
                  : "Chưa có đơn hàng chờ xử lý"}
              </p>
            </div>
          </div>
          <Link className="sd-inline-link" to="/seller/orders">
            Tất cả đơn <ArrowRight size={14} />
          </Link>
        </div>

        {loading && pendingOrders.length === 0 ? (
          <p className="muted" role="status">Đang tải đơn chờ xác nhận...</p>
        ) : pendingOrdersError ? (
          <p className="sd-error-text" role="alert">{pendingOrdersError}</p>
        ) : pendingOrders.length === 0 ? (
          <div className="sd-empty-inline good">
            <CheckCircle2 size={16} />
            <span>Tất cả đơn hàng mới đều đã được xác nhận.</span>
          </div>
        ) : (
          <div className="sd-action-list">
            {pendingOrders.map((order) => {
              const totalUnits = order.items.reduce((sum, item) => sum + item.quantity, 0);
              const firstItemName = order.items[0]?.product_name ?? "Sản phẩm";
              const extraCount = order.items.length > 1 ? ` +${order.items.length - 1} SP` : "";
              const isWorking = workingOrderId === order.id;

              return (
                <article className="sd-action-row" key={order.id}>
                  <div className="sd-action-info">
                    <div className="sd-action-top">
                      <strong>{order.order_number}</strong>
                      <span className="sd-badge pending">Chờ xác nhận</span>
                    </div>
                    <p className="sd-action-meta">
                      {order.customer_name} · {firstItemName}
                      {extraCount} ({totalUnits} món)
                    </p>
                  </div>
                  <div className="sd-action-right">
                    <b className="sd-amount">{vnd(Number(order.subtotal_amount))}</b>
                    <button
                      type="button"
                      className="sd-btn primary"
                      disabled={workingOrderId !== null || !shopActive}
                      title={!shopActive ? "Gian hàng cần ở trạng thái hoạt động để xác nhận đơn" : undefined}
                      onClick={() => void onConfirmOrder(order.id, order.order_number)}
                    >
                      {isWorking ? "Đang xác nhận…" : "Xác nhận đơn"}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      <section className="sd-panel" aria-label="Cảnh báo tồn kho thấp">
        <div className="sd-panel-head">
          <div className="sd-panel-title-row">
            <span className="sd-panel-icon danger">
              <TriangleAlert size={16} />
            </span>
            <div>
              <h3>Cảnh báo tồn kho thấp</h3>
              <p className="sd-panel-sub">Biến thể đang bán có tồn khả dụng ≤ 5</p>
            </div>
          </div>
          <Link className="sd-inline-link" to="/seller/products">
            Quản lý kho <ArrowRight size={14} />
          </Link>
        </div>

        {loading && lowStock.length === 0 ? (
          <p className="muted" role="status">Đang quét tồn kho thấp...</p>
        ) : lowStockError ? (
          <p className="sd-error-text" role="alert">{lowStockError}</p>
        ) : lowStock.length === 0 ? (
          <div className="sd-empty-inline good">
            <CheckCircle2 size={16} />
            <span>Tồn kho các biến thể đang ổn định, chưa có SKU sắp hết hàng.</span>
          </div>
        ) : (
          <div className="sd-action-list">
            {lowStock.map((item) => {
              const qtyRaw = restockQty[item.variant_id] ?? "10";
              const parsedQty = Number.parseInt(qtyRaw, 10);
              const isWorking = workingVariantId === item.variant_id;
              const attrSummary = Object.entries(item.attributes || {})
                .map(([k, v]) => `${k}: ${v}`)
                .join(" · ");

              return (
                <article className="sd-action-row stock" key={item.variant_id}>
                  <div className="sd-action-info">
                    <div className="sd-action-top">
                      <Link
                        className="sd-product-link"
                        to={`/seller/products/${item.product_id}/edit`}
                      >
                        {item.product_name}
                      </Link>
                      <span
                        className={`sd-badge ${item.available_quantity <= 0 ? "danger" : "warn"}`}
                      >
                        {item.available_quantity <= 0
                          ? "Hết hàng"
                          : `Còn ${item.available_quantity}`}
                      </span>
                    </div>
                    <p className="sd-action-meta">
                      <code>{item.sku}</code>
                      {attrSummary ? ` · ${attrSummary}` : ""} · Kho: {item.quantity_on_hand} (giữ{" "}
                      {item.quantity_reserved})
                    </p>
                  </div>
                  <div className="sd-restock-controls">
                    <input
                      type="number"
                      min={1}
                      max={1000000}
                      step={1}
                      className="sd-qty-input"
                      aria-label={`Số lượng nhập thêm cho SKU ${item.sku}`}
                      value={qtyRaw}
                      onChange={(e) =>
                        setRestockQty((prev) => ({
                          ...prev,
                          [item.variant_id]: e.target.value,
                        }))
                      }
                    />
                    <button
                      type="button"
                      className="sd-btn"
                      disabled={
                        workingVariantId !== null ||
                        !Number.isInteger(parsedQty) ||
                        parsedQty <= 0
                      }
                      onClick={() => void onRestockVariant(item.variant_id, item.sku, parsedQty)}
                    >
                      <PackagePlus size={14} />
                      {isWorking ? "Đang lưu…" : "Nhập kho"}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
