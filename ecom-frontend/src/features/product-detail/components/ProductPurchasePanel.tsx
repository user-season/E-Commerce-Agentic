import { useRef, useState } from 'react';
import { Heart, Minus, Plus, ShieldCheck, ShoppingBag, Star, Truck } from 'lucide-react';
import { useNavigate } from 'react-router';
import { vnd, type Product } from '../../../data/store';
import { useShop } from '../../../app/providers/ShopProvider';
import { useProductOptions } from '../hooks/useProductOptions';
export function ProductPurchasePanel({ product, reviewsLoading = false, reviewsError = false }: { product: Product; reviewsLoading?: boolean; reviewsError?: boolean }) {
  const shop = useShop(); const navigate = useNavigate();
  const { variant, quantity, selectVariant, setQuantity } = useProductOptions(product.variants);
  const [busy, setBusy] = useState(false); const [error, setError] = useState('');
  const lock = useRef(false);
  const loved = shop.wishlist.includes(product.id);
  const add = async (goToCart = false) => {
    if (!variant || lock.current) return;
    if (!shop.isServerCart) { navigate('/login'); return; }
    lock.current = true; setBusy(true); setError('');
    try {
      await shop.addItem(product.id, quantity, variant.id, product);
      if (goToCart) navigate('/cart');
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Không thể thêm sản phẩm. Vui lòng thử lại.'); }
    finally { lock.current = false; setBusy(false); }
  };
  return <section className="detail-purchase"><span className="detail-kicker">{product.category} / NAOH SELECTION</span><h1>{product.name}</h1>
    <div className="detail-rating"><Star size={17} fill="currentColor"/>{reviewsLoading ? <span>Đang tải đánh giá...</span> : reviewsError ? <span>Chưa tải được đánh giá</span> : <><b>{product.reviews ? product.rating : 'Chưa có'}</b><span>({product.reviews} đánh giá)</span></>}<span className="detail-rating-sep">|</span><span>Mã: {product.id}</span></div>
    <div className="detail-price"><strong>{vnd(product.price + (variant?.priceDelta ?? 0))}</strong>{product.originalPrice && <del>{vnd(product.originalPrice + (variant?.priceDelta ?? 0))}</del>}</div>
    <p className="detail-short-description">{product.description}</p>
    <div className="detail-variant-label"><b>Chọn phiên bản / SKU</b><span>{variant?.label ?? 'Tạm hết hàng'}</span></div>
    <div className="detail-variants">{product.variants.map(v => <button key={v.id} disabled={v.stock <= 0 || busy} className={variant?.id === v.id ? 'active' : ''} aria-pressed={variant?.id === v.id} onClick={() => selectVariant(v.id)}>{v.label}<small>{v.stock <= 0 ? 'Hết hàng' : `Còn ${v.stock}`}</small></button>)}</div>
    <div className="detail-quantity-label"><b>Số lượng</b><span>{variant ? `Tồn khả dụng: ${variant.stock}` : 'Không còn SKU khả dụng'}</span></div>
    {error && <p role="alert">{error}</p>}
    <div className="detail-actions"><div className="detail-quantity"><button disabled={busy || quantity <= 1 || !variant} onClick={() => setQuantity(quantity - 1)} aria-label="Giảm"><Minus size={16}/></button><output>{quantity}</output><button disabled={busy || !variant || quantity >= Math.min(variant.stock, 100)} onClick={() => setQuantity(quantity + 1)} aria-label="Tăng"><Plus size={16}/></button></div><button className="detail-add" disabled={!variant || busy} onClick={() => void add()}><ShoppingBag size={17}/>{busy ? 'Đang thêm...' : 'Thêm vào giỏ'}</button><button className={`detail-like ${loved ? 'active' : ''}`} onClick={() => shop.toggleWishlist(product.id)} aria-label="Yêu thích"><Heart fill={loved ? 'currentColor' : 'none'}/></button></div>
    <button className="buy-now" disabled={!variant || busy} onClick={() => void add(true)}>Thêm và đi tới giỏ hàng →</button>
    <div className="detail-promises"><div><Truck size={21}/><span><b>Giao hàng</b><small>Chưa tích hợp tính phí vận chuyển</small></span></div><div><ShieldCheck size={21}/><span><b>Thanh toán COD</b><small>Đăng nhập để đặt hàng; không thanh toán online</small></span></div></div>
  </section>;
}
