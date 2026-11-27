import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";
import { ArrowRight, ChevronRight, ShoppingBag } from "lucide-react";
import { useCart } from "../features/cart/hooks/useCart";
import { calculateCartTotals } from "../features/cart/utils/cartTotals";
import { CartItemRow } from "../features/cart/components/CartItemRow";
import { CartSummary } from "../features/cart/components/CartSummary";
import { useMarketplace } from "../app/providers/MarketplaceProvider";
import { mapListingSummary } from "../app/providers/marketplaceCatalog";
import { ProductCard } from "../components/product/ProductCard";
import { recommendationService } from "../lib/api";
import type { Product } from "../data/store";

function CartRecommendations({ productIds }: { productIds: string[] }) {
  const { categoryNamesById } = useMarketplace();
  const [products, setProducts] = useState<Product[]>([]);
  const [strategy, setStrategy] = useState<string>("");
  const seedKey = productIds.join(",");

  useEffect(() => {
    if (!seedKey) {
      setProducts([]);
      return;
    }
    const ids = seedKey.split(",");
    let active = true;
    recommendationService.getItemRecommendations(ids, ids, 4)
      .then((data) => {
        if (!active) return;
        const categoryMap = new Map(Object.entries(categoryNamesById));
        setStrategy(data.strategy);
        setProducts(
          data.items.slice(0, 4).map(({ product }) => mapListingSummary(product, categoryMap)),
        );
      })
      .catch(() => {
        if (active) setProducts([]);
      });
    return () => { active = false; };
  }, [seedKey, categoryNamesById]);

  if (!products.length) return null;

  const heading = strategy === "popularity_fallback"
    ? "Có thể bạn quan tâm"
    : "Gợi ý mua kèm cho giỏ hàng";

  return (
    <section className="section" aria-labelledby="cart-recommended-title">
      <div className="section-heading">
        <div>
          <span className="eyebrow">MUA KÈM</span>
          <h2 id="cart-recommended-title">{heading}</h2>
        </div>
      </div>
      <div className="product-grid">
        {products.map((product) => (
          <ProductCard key={product.id} product={product} />
        ))}
      </div>
    </section>
  );
}

export default function CartPage() {
  const navigate = useNavigate();
  const { cartLines, setQuantity, clearCart, prepareCheckout, cartError, cartLoading, isServerCart, refreshCart } = useCart();
  const [selected, setSelected] = useState<string[] | null>(null);
  const cartProductIds = useMemo(
    () => Array.from(new Set(cartLines.map((line) => String(line.product.id)))),
    [cartLines],
  );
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
      <div className="checkout-steps" aria-label="Tiến trình đặt hàng">
        <div className="checkout-step active"><span>1</span> Giỏ hàng</div>
        <span className="checkout-step-sep" aria-hidden="true" />
        <div className="checkout-step"><span>2</span> Thanh toán</div>
        <span className="checkout-step-sep" aria-hidden="true" />
        <div className="checkout-step"><span>3</span> Hoàn tất</div>
      </div>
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
      {cartProductIds.length > 0 && <CartRecommendations productIds={cartProductIds} />}
    </main>
  );
}
