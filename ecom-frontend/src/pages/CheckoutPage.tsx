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
      <div className="checkout-heading">
        <span className="eyebrow">NAOH · CHECKOUT</span>
        <h1>Thông tin thanh toán</h1>
        <p>Kiểm tra địa chỉ và sản phẩm trước khi xác nhận đơn COD.</p>
      </div>
      {checkout.totals.quantity === 0 ? (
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
          />
        </div>
      )}
    </main>
  );
}
