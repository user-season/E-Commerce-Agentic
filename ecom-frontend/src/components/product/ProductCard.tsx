import { Heart, Package, ShoppingBag, Star } from "lucide-react";
import { Link } from "react-router";
import { defaultVariant, vnd, type Product } from "../../data/store";
import { useShop } from "../../app/providers/ShopProvider";

export function ProductCard({ product }: { product: Product }) {
  const shop = useShop();
  const inStock = Boolean(defaultVariant(product));
  const loved = shop.wishlist.includes(product.id);
  const discountPct =
    product.originalPrice && product.originalPrice > product.price
      ? Math.round(((product.originalPrice - product.price) / product.originalPrice) * 100)
      : 0;
  const badgeLabel = product.tag || (discountPct >= 5 ? `-${discountPct}%` : null);

  return (
    <article className="product-card">
      <div className="product-photo">
        <Link to={`/products/${product.id}`} aria-label={product.name}>
          {product.image ? (
            <img src={product.image} loading="lazy" alt={product.name} />
          ) : (
            <div className="product-photo-fallback" aria-hidden="true">
              <Package size={32} />
            </div>
          )}
        </Link>

        {badgeLabel && (
          <span
            className={`product-tag ${badgeLabel.startsWith("-") ? "discount" : ""}`}
          >
            {badgeLabel}
          </span>
        )}

        <button
          type="button"
          className={`product-heart ${loved ? "loved" : ""}`}
          aria-label={loved ? "Bỏ yêu thích" : "Yêu thích"}
          onClick={() => shop.toggleWishlist(product.id)}
        >
          <Heart size={17} fill={loved ? "currentColor" : "none"} />
        </button>

        {product.summaryOnly ? (
          <Link className="add-cart" to={`/products/${product.id}`}>
            <ShoppingBag size={15} />
            Xem chi tiết
          </Link>
        ) : (
          <button
            type="button"
            className="add-cart"
            disabled={!inStock}
            onClick={() => {
              const variant = defaultVariant(product);
              if (variant) shop.addItem(product.id, 1, variant.id, product);
            }}
          >
            <ShoppingBag size={15} />
            {inStock ? "Thêm vào giỏ" : "Hết hàng"}
          </button>
        )}
      </div>

      <div className="product-info">
        <span className="product-category">
          {product.category}
          {product.brand ? ` · ${product.brand}` : ""}
        </span>
        <Link to={`/products/${product.id}`}>
          <h3>{product.name}</h3>
        </Link>
        <div className="rating">
          <Star size={13} fill="currentColor" aria-hidden="true" />
          <strong>{product.rating > 0 ? product.rating.toFixed(1) : "Mới"}</strong>
          <span>
            {product.reviews > 0 ? `(${product.reviews} đánh giá)` : "Sản phẩm mới"}
          </span>
        </div>
        <div className="product-prices">
          <b>
            {product.summaryOnly ? "Từ " : ""}
            {vnd(product.price)}
          </b>
          {product.originalPrice && product.originalPrice > product.price && (
            <del>{vnd(product.originalPrice)}</del>
          )}
        </div>
      </div>
    </article>
  );
}
