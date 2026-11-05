import { ArrowRight, ShieldCheck } from 'lucide-react';
import { vnd } from '../../../data/store';
import type { getCheckoutTotals } from '../utils/checkoutTotals';
type Props = {
  totals: ReturnType<typeof getCheckoutTotals>;
  error: string;
  submitting: boolean;
  onSubmit: () => void;
};
export function CheckoutSummary({ totals, error, submitting, onSubmit }: Props) {
  return <aside className="checkout-card checkout-summary"><h2>Tóm tắt đơn hàng</h2>
    <div className="checkout-summary-row"><span>Tạm tính ({totals.quantity} sản phẩm)</span><b>{vnd(totals.subtotal)}</b></div>
    <div className="checkout-summary-row"><span>Phí vận chuyển</span><b>Chưa bao gồm</b></div>
    <div className="checkout-grand-total"><span>Tổng tiền sản phẩm</span><strong>{vnd(totals.subtotal)}</strong></div>
    {error && <p role="alert" className="checkout-error">{error}</p>}
    <button className="checkout-submit" disabled={!totals.quantity || submitting} onClick={onSubmit}>
      {submitting ? 'Đang tạo đơn...' : 'Đặt hàng COD'} <ArrowRight size={17}/>
    </button>
    <p className="checkout-hint"><ShieldCheck size={15}/> Đơn hàng được tạo trên hệ thống. Thanh toán khi nhận hàng.</p>
  </aside>;
}
