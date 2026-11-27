import { ArrowRight, ShieldCheck, Truck } from "lucide-react";
import { vnd } from "../../../data/store";
import type { calculateCartTotals } from "../utils/cartTotals";

type Totals = ReturnType<typeof calculateCartTotals>;

export function CartSummary({
  totals,
  onCheckout,
}: {
  totals: Totals;
  onCheckout: () => void;
}) {
  return (
    <aside className="cart-page-summary">
      <h2>Thông tin đơn hàng</h2>
      <div className="cart-page-summary-line">
        <span>Sản phẩm đã chọn ({totals.count})</span>
        <strong>{vnd(totals.subtotal)}</strong>
      </div>
      <div className="cart-page-summary-line">
        <span>Tiết kiệm so với giá gốc</span>
        <strong className="cart-page-saving">−{vnd(totals.savings)}</strong>
      </div>
      <div className="cart-page-summary-line">
        <span>Phí vận chuyển dự kiến</span>
        <strong>
          {totals.shippingEstimate === 0 ? "Miễn phí" : vnd(totals.shippingEstimate)}
        </strong>
      </div>
      <div className="cart-page-total">
        <span>Thanh toán dự kiến</span>
        <strong>{vnd(totals.total)}</strong>
      </div>
      <p className="cart-page-summary-note">
        Giá và tồn kho cuối cùng được xác nhận trực tiếp từ hệ thống ở bước thanh toán.
      </p>
      <button
        type="button"
        className="cart-page-checkout"
        disabled={!totals.count}
        onClick={onCheckout}
      >
        Tiến hành thanh toán <ArrowRight size={17} />
      </button>
      <div className="cart-page-trust">
        <ShieldCheck size={16} aria-hidden="true" /> Bảo vệ quyền lợi người mua
      </div>
      <div className="cart-page-trust">
        <Truck size={16} aria-hidden="true" /> Miễn phí vận chuyển tiêu chuẩn từ 499K
      </div>
    </aside>
  );
}
