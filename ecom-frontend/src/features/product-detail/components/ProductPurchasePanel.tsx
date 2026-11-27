import { useRef, useState } from 'react';
import {
  Check,
  Heart,
  Minus,
  Package,
  Plus,
  RotateCcw,
  Share2,
  ShieldCheck,
  ShoppingBag,
  Star,
  Store,
  Tag,
  Truck,
  Zap,
} from 'lucide-react';
import { Link, useLocation, useNavigate } from 'react-router';
import { vnd, type Product } from '../../../data/store';
import { useAuth } from '../../../app/providers/AuthProvider';
import { useShop } from '../../../app/providers/ShopProvider';
import type { PublicProductDetail } from '../../../lib/api/services/catalogService';
import { useProductOptions } from '../hooks/useProductOptions';
import { formatVariantLabel } from '../utils/formatAttributes';
import { DirectCheckoutModal } from './DirectCheckoutModal';

type Props = {
  product: Product;
  detail?: PublicProductDetail;
  selectedVariantId?: string;
  onSelectVariant?: (variantId: string) => void;
  onJumpToReviews?: () => void;
  reviewsLoading?: boolean;
  reviewsError?: boolean;
};

export function ProductPurchasePanel({
  product,
  detail,
  selectedVariantId,
  onSelectVariant,
  onJumpToReviews,
  reviewsLoading = false,
  reviewsError = false,
}: Props) {
  const auth = useAuth();
  const shop = useShop();
  const navigate = useNavigate();
  const location = useLocation();
  const internalOptions = useProductOptions(product.variants);
  const [controlledQty, setControlledQty] = useState(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [copiedLink, setCopiedLink] = useState(false);
  const [directCheckoutOpen, setDirectCheckoutOpen] = useState(false);
  const lock = useRef(false);

  const isControlled = selectedVariantId !== undefined && onSelectVariant !== undefined;
  const variant = isControlled
    ? product.variants.find((v) => v.id === selectedVariantId && v.stock > 0) ??
      product.variants.find((v) => v.stock > 0)
    : internalOptions.variant;
  const quantity = isControlled
    ? Math.max(1, Math.min(variant?.stock ?? 1, 99, controlledQty))
    : internalOptions.quantity;

  const handleSelectVariant = (id: string) => {
    if (!product.variants.some((v) => v.id === id && v.stock > 0)) return;
    if (isControlled) {
      onSelectVariant(id);
      setControlledQty(1);
    } else {
      internalOptions.selectVariant(id);
    }
  };

  const handleSetQuantity = (qty: number) => {
    const clamped = Math.max(1, Math.min(variant?.stock ?? 1, 99, Math.floor(qty) || 1));
    if (isControlled) setControlledQty(clamped);
    else internalOptions.setQuantity(clamped);
  };

  const activeApiVariant = detail?.variants.find((item) => item.id === variant?.id) ?? detail?.selected_variant;
  const loved = shop.wishlist.includes(product.id);
  const currentPrice = product.price + (variant?.priceDelta ?? 0);
  const minPrice = Number(detail?.min_price ?? product.price);
  const maxPrice = Number(detail?.max_price ?? minPrice);
  const hasPriceRange = Number.isFinite(maxPrice) && maxPrice > minPrice;
  const totalStock =
    detail?.total_stock ?? product.variants.reduce((sum, item) => sum + Math.max(0, item.stock), 0);
  const soldCount = detail?.sold_count ?? 0;
  const categoryTrail = detail?.category_path?.length ? detail.category_path.join(' › ') : product.category;

  const stockTone =
    !variant || variant.stock <= 0 ? 'out' : variant.stock <= 5 ? 'low' : 'in';
  const stockLabel =
    !variant || variant.stock <= 0
      ? 'Tạm hết hàng'
      : variant.stock <= 5
        ? `Sắp hết hàng (còn ${variant.stock})`
        : `Còn hàng (${variant.stock})`;

  const add = async (goToCart = false) => {
    if (!variant || lock.current) return;
    if (!shop.isServerCart) {
      navigate('/auth/login');
      return;
    }
    lock.current = true;
    setBusy(true);
    setError('');
    try {
      await shop.addItem(product.id, quantity, variant.id, product);
      if (goToCart) navigate('/cart');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể thêm sản phẩm. Vui lòng thử lại.');
    } finally {
      lock.current = false;
      setBusy(false);
    }
  };

  const shareProduct = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopiedLink(true);
      window.setTimeout(() => setCopiedLink(false), 1800);
    } catch {
      shop.notify('Không thể sao chép liên kết trên trình duyệt này.');
    }
  };

  const handleDirectBuy = () => {
    if (!variant || busy) return;
    setError('');
    if (!auth.isAuthenticated) {
      navigate('/auth/login', {
        state: { from: location.pathname + location.search },
      });
      return;
    }
    if (!auth.isCustomer) {
      setError('Chỉ tài khoản khách hàng mới có thể đặt mua trực tiếp.');
      return;
    }
    setDirectCheckoutOpen(true);
  };

  const activeVariantLabel = activeApiVariant
    ? formatVariantLabel(activeApiVariant.attributes, activeApiVariant.sku)
    : variant?.label ?? '';

  return (
    <section className="detail-purchase">
      <div className="detail-kicker-row">
        <span className="detail-kicker">
          {product.category}
          {detail?.brand_name ? ` · ${detail.brand_name}` : ''}
        </span>
        <span className={`detail-stock-badge ${stockTone}`}>{stockLabel}</span>
      </div>

      <h1>{product.name}</h1>

      <div className="detail-meta-bar">
        <button
          type="button"
          className="detail-rating-btn"
          onClick={onJumpToReviews}
          disabled={!onJumpToReviews}
        >
          <Star size={16} fill="currentColor" />
          {reviewsLoading ? (
            <span>Đang tải đánh giá...</span>
          ) : reviewsError ? (
            <span>Chưa tải được đánh giá</span>
          ) : (
            <>
              <b>{product.reviews ? product.rating.toFixed(1) : 'Chưa có'}</b>
              <span>({product.reviews} đánh giá)</span>
            </>
          )}
        </button>
        <span className="detail-rating-sep">|</span>
        <span className="detail-meta-stat">
          <b>{soldCount.toLocaleString('vi-VN')}</b> đã bán
        </span>
        <span className="detail-rating-sep">|</span>
        <span className="detail-meta-stat">
          SKU: <code>{activeApiVariant?.sku ?? String(product.id).slice(0, 8)}</code>
        </span>
      </div>

      <div className="detail-price-box">
        <div className="detail-price">
          <strong>{vnd(currentPrice)}</strong>
          {product.originalPrice && (
            <del>{vnd(product.originalPrice + (variant?.priceDelta ?? 0))}</del>
          )}
        </div>
        {hasPriceRange && (
          <span className="detail-price-range">
            Khoảng giá phiên bản: {vnd(minPrice)} – {vnd(maxPrice)}
          </span>
        )}
      </div>

      {product.description && (
        <p className="detail-short-description">{product.description}</p>
      )}

      <div className="detail-quick-facts">
        <div className="detail-quick-fact">
          <Tag size={15} />
          <div>
            <span>Thương hiệu</span>
            <strong>{detail?.brand_name || 'Đang cập nhật'}</strong>
          </div>
        </div>
        <div className="detail-quick-fact">
          <Package size={15} />
          <div>
            <span>Danh mục</span>
            {detail?.category_id ? (
              <Link to={`/products?category_id=${encodeURIComponent(detail.category_id)}`}>
                {categoryTrail}
              </Link>
            ) : (
              <strong>{categoryTrail}</strong>
            )}
          </div>
        </div>
        <div className="detail-quick-fact">
          <Store size={15} />
          <div>
            <span>Gian hàng</span>
            <Link to={`/shops/${product.sellerId}`}>{detail?.shop_name || 'Cửa hàng NAOH'}</Link>
          </div>
        </div>
        <div className="detail-quick-fact">
          <ShoppingBag size={15} />
          <div>
            <span>Tổng tồn kho</span>
            <strong>
              {totalStock} SP · {product.variants.length} phiên bản
            </strong>
          </div>
        </div>
      </div>

      <div className="detail-variant-label">
        <b>Chọn phiên bản / SKU</b>
        <span>{variant?.label ?? 'Tạm hết hàng'}</span>
      </div>
      <div className="detail-variants">
        {product.variants.map((v) => {
          const apiVar = detail?.variants.find((item) => item.id === v.id);
          const label = apiVar ? formatVariantLabel(apiVar.attributes, apiVar.sku) : v.label;
          const variantPrice = product.price + v.priceDelta;
          return (
            <button
              key={v.id}
              type="button"
              disabled={v.stock <= 0 || busy}
              className={variant?.id === v.id ? 'active' : ''}
              aria-pressed={variant?.id === v.id}
              onClick={() => handleSelectVariant(v.id)}
            >
              <span className="detail-variant-title">{label}</span>
              <small className="detail-variant-sub">
                {hasPriceRange ? `${vnd(variantPrice)} · ` : ''}
                {v.stock <= 0 ? 'Hết hàng' : `Còn ${v.stock}`}
              </small>
            </button>
          );
        })}
      </div>

      <div className="detail-quantity-label">
        <b>Số lượng</b>
        <span>{variant ? `Tồn khả dụng: ${variant.stock}` : 'Không còn SKU khả dụng'}</span>
      </div>
      {error && (
        <p className="detail-error-msg" role="alert">
          {error}
        </p>
      )}
      <div className="detail-actions">
        <div className="detail-quantity">
          <button
            type="button"
            disabled={busy || quantity <= 1 || !variant}
            onClick={() => handleSetQuantity(quantity - 1)}
            aria-label="Giảm"
          >
            <Minus size={16} />
          </button>
          <output>{quantity}</output>
          <button
            type="button"
            disabled={busy || !variant || quantity >= Math.min(variant.stock, 99)}
            onClick={() => handleSetQuantity(quantity + 1)}
            aria-label="Tăng"
          >
            <Plus size={16} />
          </button>
        </div>
        <button
          type="button"
          className="detail-add"
          disabled={!variant || busy}
          onClick={() => void add()}
        >
          <ShoppingBag size={17} />
          {busy ? 'Đang thêm...' : 'Thêm vào giỏ'}
        </button>
        <button
          type="button"
          className={`detail-like ${loved ? 'active' : ''}`}
          onClick={() => shop.toggleWishlist(product.id)}
          aria-label="Yêu thích"
          title={loved ? 'Bỏ yêu thích' : 'Lưu vào yêu thích'}
        >
          <Heart size={18} fill={loved ? 'currentColor' : 'none'} />
        </button>
        <button
          type="button"
          className="detail-like"
          onClick={() => void shareProduct()}
          aria-label="Sao chép liên kết sản phẩm"
          title={copiedLink ? 'Đã sao chép liên kết' : 'Sao chép liên kết sản phẩm'}
        >
          {copiedLink ? <Check size={18} /> : <Share2 size={18} />}
        </button>
      </div>

      <button
        type="button"
        className="buy-now buy-now-direct"
        disabled={!variant || busy}
        onClick={handleDirectBuy}
      >
        <Zap size={16} aria-hidden="true" />
        Mua ngay — Thanh toán trực tiếp
      </button>

      {variant && (
        <DirectCheckoutModal
          open={directCheckoutOpen}
          onClose={() => setDirectCheckoutOpen(false)}
          product={product}
          variant={variant}
          variantLabel={activeVariantLabel}
          unitPrice={currentPrice}
          quantity={quantity}
          onQuantityChange={handleSetQuantity}
        />
      )}

      <div className="detail-promises">
        <div>
          <Truck size={20} />
          <span>
            <b>Vận chuyển &amp; Theo dõi đơn</b>
            <small>Cập nhật trạng thái giao hàng trực tiếp trong mục Đơn hàng</small>
          </span>
        </div>
        <div>
          <ShieldCheck size={20} />
          <span>
            <b>Thanh toán COD an toàn</b>
            <small>Kiểm tra thông tin đơn hàng trước khi xác nhận đặt mua</small>
          </span>
        </div>
        <div>
          <RotateCcw size={20} />
          <span>
            <b>Hỗ trợ đổi trả &amp; Tư vấn</b>
            <small>Nhắn tin trực tiếp với gian hàng hoặc gửi yêu cầu trả hàng khi cần</small>
          </span>
        </div>
      </div>
    </section>
  );
}
