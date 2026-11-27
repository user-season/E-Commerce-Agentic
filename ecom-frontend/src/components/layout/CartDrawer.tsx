import { useEffect } from "react";
import { Link } from "react-router";
import { ArrowRight, CheckCircle2, Minus, Package, Plus, ShoppingBag, Trash2, Truck, X } from "lucide-react";
import { useShop } from "../../app/providers/ShopProvider";
import { vnd } from "../../data/store";

const FREE_SHIPPING_THRESHOLD = 499_000;

export function CartDrawer({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { cartLines, setQuantity } = useShop();

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const subtotal = cartLines.reduce((sum, line) => sum + line.lineTotal, 0);
  const totalItems = cartLines.reduce((sum, line) => sum + line.quantity, 0);
  const remaining = Math.max(0, FREE_SHIPPING_THRESHOLD - subtotal);
  const progressPct = Math.min(100, Math.round((subtotal / FREE_SHIPPING_THRESHOLD) * 100));
  const freeShippingUnlocked = subtotal >= FREE_SHIPPING_THRESHOLD;

  return (
    <div className="overlay cart-overlay" onMouseDown={onClose}>
      <aside
        className="cart-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Giỏ hàng của bạn"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="cart-heading">
          <div>
            <span className="eyebrow">GIỎ HÀNG · {totalItems} SẢN PHẨM</span>
            <h2>Giỏ hàng của bạn</h2>
          </div>
          <button
            type="button"
            className="icon-button"
            onClick={onClose}
            aria-label="Đóng giỏ hàng"
          >
            <X size={21} />
          </button>
        </div>

        {cartLines.length > 0 && (
          <div className="cart-shipping-bar">
            <div className={`cart-shipping-text ${freeShippingUnlocked ? "unlocked" : ""}`}>
              {freeShippingUnlocked ? (
                <>
                  <CheckCircle2 size={16} />
                  <span>Bạn đã đủ điều kiện miễn phí vận chuyển tiêu chuẩn!</span>
                </>
              ) : (
                <>
                  <Truck size={16} />
                  <span>
                    Mua thêm <strong>{vnd(remaining)}</strong> để được miễn phí vận chuyển
                  </span>
                </>
              )}
            </div>
            <div className="cart-shipping-track" aria-hidden="true">
              <div
                className={`cart-shipping-fill ${freeShippingUnlocked ? "unlocked" : ""}`}
                style={{ width: `${progressPct}%` }}
              />
            </div>
          </div>
        )}

        <div className="cart-body">
          {cartLines.length === 0 ? (
            <div className="empty-cart">
              <div className="empty-cart-icon">
                <ShoppingBag size={30} />
              </div>
              <h3>Giỏ hàng đang trống</h3>
              <p>Khám phá các sản phẩm công nghệ và phong cách sống nổi bật tại NAOH.</p>
              <Link to="/products" className="btn btn-dark" onClick={onClose}>
                Khám phá sản phẩm <ArrowRight size={16} />
              </Link>
            </div>
          ) : (
            cartLines.map((line) => (
              <article className="cart-line" key={line.key}>
                <Link
                  to={`/products/${line.productId}`}
                  className="cart-line-thumb"
                  onClick={onClose}
                >
                  {line.product.image ? (
                    <img src={line.product.image} alt={line.product.name} />
                  ) : (
                    <div className="product-photo-fallback" aria-hidden="true">
                      <Package size={22} />
                    </div>
                  )}
                </Link>
                <div className="cart-line-text">
                  <div className="cart-line-head">
                    <Link to={`/products/${line.productId}`} onClick={onClose}>
                      <strong>{line.product.name}</strong>
                    </Link>
                    <button
                      type="button"
                      className="cart-line-remove"
                      onClick={() => setQuantity(line.key, 0)}
                      aria-label={`Xóa ${line.product.name}`}
                      title="Xóa sản phẩm"
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                  <span className="cart-line-variant">
                    {line.variant.label} · {vnd(line.unitPrice)}
                  </span>
                  <div className="cart-line-controls">
                    <div className="quantity">
                      <button
                        type="button"
                        onClick={() => setQuantity(line.key, line.quantity - 1)}
                        aria-label="Giảm số lượng"
                      >
                        <Minus size={13} />
                      </button>
                      <span>{line.quantity}</span>
                      <button
                        type="button"
                        onClick={() => setQuantity(line.key, line.quantity + 1)}
                        disabled={line.quantity >= line.variant.stock}
                        aria-label="Tăng số lượng"
                      >
                        <Plus size={13} />
                      </button>
                    </div>
                    <span className="cart-line-price">{vnd(line.lineTotal)}</span>
                  </div>
                </div>
              </article>
            ))
          )}
        </div>

        {cartLines.length > 0 && (
          <div className="cart-footer">
            <div className="subtotal">
              <span>Tạm tính</span>
              <strong>{vnd(subtotal)}</strong>
            </div>
            <p>Phí vận chuyển và ưu đãi được xác nhận rõ ràng ở bước thanh toán.</p>
            <div className="cart-footer-actions">
              <Link
                to="/cart"
                className="btn btn-outline checkout-link"
                onClick={onClose}
              >
                Xem giỏ hàng
              </Link>
              <Link
                to="/checkout"
                className="btn btn-dark checkout-link"
                onClick={onClose}
              >
                Thanh toán <ArrowRight size={15} />
              </Link>
            </div>
            <button type="button" className="text-link" onClick={onClose}>
              Tiếp tục mua sắm
            </button>
          </div>
        )}
      </aside>
    </div>
  );
}
