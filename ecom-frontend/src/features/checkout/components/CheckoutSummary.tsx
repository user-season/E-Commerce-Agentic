import { ArrowRight, ShieldCheck } from 'lucide-react';
import { vnd } from '../../../data/store';
import type { getCheckoutTotals } from '../utils/checkoutTotals';
type Props={totals:ReturnType<typeof getCheckoutTotals>;voucherCode:string;onVoucherChange:(v:string)=>void;onSubmit:()=>void;error:string};
export function CheckoutSummary({totals,voucherCode,onVoucherChange,onSubmit,error}:Props){return <aside className="checkout-card checkout-summary"><h2>Tóm tắt thanh toán</h2><label className="checkout-voucher-label" htmlFor="checkout-voucher">Mã ưu đãi</label><input id="checkout-voucher" className="checkout-voucher" value={voucherCode} onChange={e=>onVoucherChange(e.target.value)} placeholder="NAOH50 hoặc WELCOME20"/>
  {voucherCode.trim()&&<small className={totals.eligible?'checkout-valid':'checkout-invalid'}>{totals.eligible?'Voucher hợp lệ':'Không hợp lệ hoặc chưa đủ điều kiện'}</small>}
  <div className="checkout-summary-row"><span>Tạm tính ({totals.quantity} sản phẩm)</span><b>{vnd(totals.subtotal)}</b></div><div className="checkout-summary-row"><span>Giảm giá</span><b>−{vnd(totals.discount)}</b></div><div className="checkout-summary-row"><span>Vận chuyển</span><b>{totals.shippingFee===0?'Miễn phí':vnd(totals.shippingFee)}</b></div><div className="checkout-grand-total"><span>Tổng thanh toán</span><strong>{vnd(totals.total)}</strong></div>
  {error&&<p role="alert" className="checkout-error">{error}</p>}<button className="checkout-submit" disabled={!totals.quantity} onClick={onSubmit}>Xác nhận đơn hàng demo <ArrowRight size={17}/></button><p className="checkout-hint"><ShieldCheck size={15}/> Đơn demo được lưu trong trình duyệt. Không có thanh toán, giao hàng hoặc đặt hàng thật.</p>
</aside>}
