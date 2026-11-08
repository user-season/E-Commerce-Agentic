import { ArrowRight, ShieldCheck } from 'lucide-react';
import { vnd } from '../../../data/store';
import type { getCheckoutTotals } from '../utils/checkoutTotals';
type Props = {
  totals: ReturnType<typeof getCheckoutTotals>;
  error: string;
  submitting: boolean;
  onSubmit: () => void;
  canSubmit?: boolean;
  quoteLoading?: boolean;
  quoteError?: string;
  onRefreshQuote?: () => void;
};
export function CheckoutSummary({ totals, error, submitting, onSubmit, canSubmit = false, quoteLoading, quoteError, onRefreshQuote }: Props) {
  return <aside className="checkout-card checkout-summary"><h2>Tóm tắt đơn hàng</h2>
    <div className="checkout-summary-row"><span>Tạm tính ({totals.quantity} sản phẩm)</span><b>{vnd(totals.subtotal)}</b></div>
    <div className="checkout-summary-row"><span>Phí vận chuyển</span><b>Miễn phí cho mọi shop</b></div>
    <div className="checkout-grand-total"><span>Tổng cần trả khi nhận</span><strong>{vnd(totals.total)}</strong></div>
    {quoteLoading && <p role="status">Đang xác nhận báo giá cuối từ hệ thống...</p>}
    {quoteError && <p role="alert">{quoteError} <button onClick={onRefreshQuote}>Tải lại báo giá</button></p>}
    {error && <p role="alert" className="checkout-error">{error}</p>}
    <button className="checkout-submit" disabled={!totals.quantity || submitting || !canSubmit} onClick={onSubmit}>
      {submitting ? 'Đang tạo đơn...' : 'Đặt hàng COD'} <ArrowRight size={17}/>
    </button>
    <p className="checkout-hint"><ShieldCheck size={15}/> Đơn hàng được tạo trên hệ thống. Thanh toán khi nhận hàng.</p>
  </aside>;
}
