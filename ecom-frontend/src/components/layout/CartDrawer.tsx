import { Link } from "react-router";
import { Minus, Plus, ShoppingBag, X } from "lucide-react";
import { useShop } from "../../app/providers/ShopProvider";
import { vnd } from "../../data/store";
export function CartDrawer({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { cartLines, setQuantity } = useShop();
  if (!open) return null;
  const subtotal = cartLines.reduce((sum, line) => sum + line.lineTotal, 0);
  return (
    <div className="overlay cart-overlay" onMouseDown={onClose}>
      <aside className="cart-drawer" onMouseDown={(e) => e.stopPropagation()}>
        <div className="cart-heading">
          <div>
            <span className="eyebrow">YOUR BAG</span>
            <h2>Giỏ hàng của bạn</h2>
          </div>
          <button
            className="icon-button"
            onClick={onClose}
            aria-label="Đóng giỏ hàng"
          >
            <X />
          </button>
        </div>
        <div className="cart-body">
          {cartLines.length === 0 ? (
            <div className="empty-cart">
              <ShoppingBag size={45} />
              <h3>Giỏ hàng trống</h3>
              <p>Hãy chọn sản phẩm bạn yêu thích.</p>
              <Link to="/products" className="btn btn-dark" onClick={onClose}>
                Khám phá sản phẩm
              </Link>
            </div>
          ) : (
            cartLines.map((line) => (
              <article className="cart-line" key={line.key}>
                <Link to={`/products/${line.productId}`} onClick={onClose}>
                  <img src={line.product.image} alt={line.product.name} />
                </Link>
                <div className="cart-line-text">
                  <Link to={`/products/${line.productId}`} onClick={onClose}>
                    <strong>{line.product.name}</strong>
                  </Link>
                  <span>
                    {line.variant.label} · {vnd(line.unitPrice)}
                  </span>
                  <div className="quantity">
                    <button
                      onClick={() => setQuantity(line.key, line.quantity - 1)}
                      aria-label="Giảm số lượng"
                    >
                      <Minus size={14} />
                    </button>
                    <span>{line.quantity}</span>
                    <button
                      onClick={() => setQuantity(line.key, line.quantity + 1)}
                      disabled={line.quantity >= line.variant.stock}
                      aria-label="Tăng số lượng"
                    >
                      <Plus size={14} />
                    </button>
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
            <p>Chưa bao gồm phí vận chuyển và voucher.</p>
            <Link
              to="/cart"
              className="btn btn-dark checkout-link"
              onClick={onClose}
            >
              Xem giỏ hàng
            </Link>
            <button className="text-link" onClick={onClose}>
              Tiếp tục mua sắm
            </button>
          </div>
        )}
      </aside>
    </div>
  );
}
