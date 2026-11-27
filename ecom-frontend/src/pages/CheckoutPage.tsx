import { Link } from "react-router";
import { ArrowRight, ChevronRight } from "lucide-react";
import { useCheckout } from "../features/checkout/hooks/useCheckout";
import { AddressSection } from "../features/checkout/components/AddressSection";
import { CheckoutOrderItems } from "../features/checkout/components/CheckoutOrderItems";
import { CheckoutSummary } from "../features/checkout/components/CheckoutSummary";
export default function CheckoutPage() {
  const checkout = useCheckout();
  return (
    <main className="checkout-page container">
      <nav className="checkout-crumb">
        <Link to="/">Trang chủ</Link>
        <ChevronRight size={15} />
        <Link to="/cart">Giỏ hàng</Link>
        <ChevronRight size={15} />
        <span>Thanh toán</span>
      </nav>
      <div className="checkout-steps" aria-label="Tiến trình đặt hàng">
        <Link to="/cart" className="checkout-step done"><span>✓</span> Giỏ hàng</Link>
        <span className="checkout-step-sep" aria-hidden="true" />
        <div className="checkout-step active"><span>2</span> Thanh toán</div>
        <span className="checkout-step-sep" aria-hidden="true" />
        <div className="checkout-step"><span>3</span> Hoàn tất</div>
      </div>
      <div className="checkout-heading">
        <span className="eyebrow">NAOH · THANH TOÁN</span>
        <h1>Thông tin thanh toán</h1>
        <p>Kiểm tra địa chỉ nhận hàng và sản phẩm trước khi xác nhận đơn.</p>
      </div>
      {checkout.recovering ? <section className="checkout-card">
        <h2>Kiểm tra kết quả đơn vừa gửi</h2>
        <p>Hệ thống giữ nguyên yêu cầu trước. Kiểm tra lại không tạo thêm đơn hoặc tính tiền lần nữa.</p>
        {checkout.error && <p role="alert">{checkout.error}</p>}
        <button disabled={checkout.submitting} onClick={() => void checkout.placeOrder()}>
          {checkout.submitting ? 'Đang kiểm tra...' : 'Kiểm tra lại đơn vừa gửi'}
        </button>
      </section> : checkout.cartLoading ? <p role="status">Đang tải giỏ hàng...</p>
      : checkout.cartError ? <div role="alert"><p>{checkout.cartError}</p><button onClick={() => void checkout.refreshCart().catch(() => undefined)}>Tải lại giỏ</button></div>
      : checkout.totals.quantity === 0 ? (
        <div className="checkout-empty">
          <h2>Không có sản phẩm để thanh toán</h2>
          <Link to="/cart">
            Quay lại giỏ hàng <ArrowRight size={16} />
          </Link>
        </div>
      ) : (
        <div className="checkout-layout">
          <div className="checkout-main">
            <AddressSection
              addresses={checkout.addresses}
              loading={checkout.addressesLoading}
              selected={checkout.addressId}
              onChange={checkout.setAddressId}
            />
            <CheckoutOrderItems totals={checkout.totals} />
            <section className="checkout-card">
              <h2>Phương thức thanh toán</h2>
              <p>Thanh toán khi nhận hàng (COD)</p>
            </section>
          </div>
          <CheckoutSummary
            totals={checkout.totals}
            onSubmit={checkout.placeOrder}
            submitting={checkout.submitting}
            error={checkout.error}
            canSubmit={checkout.canSubmit}
            quoteLoading={checkout.quoteLoading}
            quoteError={checkout.quoteError}
            onRefreshQuote={checkout.refreshQuote}
          />
        </div>
      )}
    </main>
  );
}
