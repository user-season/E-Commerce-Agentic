import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";
import { ArrowRight, ChevronRight, ShoppingBag } from "lucide-react";
import { useCart } from "../features/cart/hooks/useCart";
import { calculateCartTotals } from "../features/cart/utils/cartTotals";
import { CartItemRow } from "../features/cart/components/CartItemRow";
import { CartSummary } from "../features/cart/components/CartSummary";
export default function CartPage() {
  const navigate = useNavigate();
  const { cartLines, setQuantity, clearCart, prepareCheckout, cartError, cartLoading, isServerCart, refreshCart } = useCart();
  const [selected, setSelected] = useState<string[] | null>(null);
  const selectedKeys =
    selected === null
      ? cartLines.map((l) => l.key)
      : selected.filter((k) => cartLines.some((l) => l.key === k));
  const lines = useMemo(
    () => cartLines.filter((line) => selectedKeys.includes(line.key)),
    [cartLines, selectedKeys.join("|")],
  );
  const totals = calculateCartTotals(lines);
  const allSelected =
    cartLines.length > 0 && selectedKeys.length === cartLines.length;
  const selectOne = (key: string, checked: boolean) =>
    setSelected((prev) => {
      const current = prev === null ? cartLines.map((l) => l.key) : prev;
      return checked
        ? [...new Set([...current, key])]
        : current.filter((x) => x !== key);
    });
  const checkout = () => {
    if (!lines.length) return;
    prepareCheckout(lines.map((line) => line.key));
    navigate("/checkout");
  };
  return (
    <main className="cart-page container">
      <nav className="cart-page-breadcrumb">
        <Link to="/">Trang chủ</Link>
        <ChevronRight size={15} />
        <span>Giỏ hàng</span>
      </nav>
      <div className="cart-page-heading">
        <div>
          <span className="eyebrow">NAOH SHOP</span>
          <h1>Giỏ hàng của bạn</h1>
          <p>Kiểm tra từng SKU trước khi thanh toán.</p>
        </div>
        <Link to="/products">
          Tiếp tục mua sắm <ArrowRight size={17} />
        </Link>
      </div>
      {cartLoading ? <p role="status">Đang tải giỏ hàng...</p>
      : cartError ? <div role="alert"><p>{cartError}</p><button onClick={() => void refreshCart().catch(() => undefined)}>Tải lại giỏ</button></div>
      : cartLines.length === 0 ? (
        <div className="cart-page-empty">
          <ShoppingBag size={50} />
          <h2>Giỏ hàng trống</h2>
          <p>Khám phá sản phẩm NAOH và thêm món đồ yêu thích.</p>
          <Link to="/products" className="cart-page-checkout">
            Khám phá ngay <ArrowRight size={17} />
          </Link>
        </div>
      ) : (
        <div className="cart-page-layout">
          {cartError && <p role="alert" className="cart-page-error">{cartError}</p>}
          {cartLoading && <p role="status">Đang đồng bộ giỏ hàng...</p>}
          <section className="cart-page-list">
            <div className="cart-page-list-toolbar">
              <label>
                <input
                  type="checkbox"
                  checked={allSelected}
                  onChange={(e) => setSelected(e.target.checked ? null : [])}
                />{" "}
                Chọn tất cả ({cartLines.length} SKU)
              </label>
              <button
                onClick={() => {
                  if (window.confirm("Xóa toàn bộ sản phẩm khỏi giỏ hàng?")) {
                    void clearCart().then(() => setSelected(null)).catch(() => undefined);
                  }
                }}
              >
                Xóa tất cả
              </button>
            </div>
            {cartLines.map((line) => (
              <CartItemRow
                key={line.key}
                line={line}
                selected={selectedKeys.includes(line.key)}
                onSelect={(checked) => selectOne(line.key, checked)}
                disableIncrease={isServerCart && line.quantity >= line.variant.stock}
                onQuantityChange={(quantity) => void setQuantity(line.key, quantity).catch(() => undefined)}
                onRemove={() => void setQuantity(line.key, 0).catch(() => undefined)}
              />
            ))}
          </section>
          <CartSummary totals={totals} onCheckout={checkout} />
        </div>
      )}
    </main>
  );
}
