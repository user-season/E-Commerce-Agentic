import { Heart, MessageCircle, Package, Star, Store } from 'lucide-react';
import { Link } from 'react-router';
import { useMarketplace } from '../../../app/providers/MarketplaceProvider';
import type { PublicShopSummary } from '../../../lib/api/services/catalogService';
import { formatDateVi } from '../utils/formatAttributes';

type Props = {
  shopId: string;
  shopName: string;
  shop?: PublicShopSummary | null;
};

export function ProductShopCard({ shopId, shopName, shop }: Props) {
  const { followedShops, setFollowedShops } = useMarketplace();
  const followed = followedShops.includes(shopId);

  const displayName = shop?.name || shopName;
  const description = shop?.description || 'Gian hàng chính thức đang hoạt động trên NAOH Marketplace.';

  return (
    <section className="detail-shop-card" aria-label="Thông tin gian hàng">
      <div className="detail-shop-identity">
        <div className="detail-shop-avatar">
          {shop?.logo_url ? (
            <img src={shop.logo_url} alt={displayName} />
          ) : (
            <Store size={28} />
          )}
        </div>
        <div className="detail-shop-main">
          <div className="detail-shop-title-row">
            <Link to={`/shops/${shopId}`} className="detail-shop-name">
              {displayName}
            </Link>
            <span className="detail-shop-status">Đang hoạt động</span>
          </div>
          <p className="detail-shop-desc">{description}</p>
        </div>
      </div>

      <div className="detail-shop-stats">
        <div className="detail-shop-stat">
          <span>
            <Package size={14} /> Sản phẩm
          </span>
          <strong>{shop ? shop.product_count.toLocaleString('vi-VN') : '—'}</strong>
        </div>
        <div className="detail-shop-stat">
          <span>
            <Star size={14} /> Đánh giá shop
          </span>
          <strong>
            {shop && shop.review_count > 0
              ? `${shop.average_rating.toFixed(1)}/5 (${shop.review_count})`
              : 'Chưa có'}
          </strong>
        </div>
        {shop?.created_at && (
          <div className="detail-shop-stat">
            <span>Tham gia từ</span>
            <strong>{formatDateVi(shop.created_at)}</strong>
          </div>
        )}
      </div>

      <div className="detail-shop-actions">
        <Link className="detail-shop-btn primary" to={`/shops/${shopId}`}>
          <Store size={15} />
          Xem gian hàng
        </Link>
        <Link
          className="detail-shop-btn"
          to={`/account/messages?shopId=${encodeURIComponent(shopId)}`}
        >
          <MessageCircle size={15} />
          Nhắn tin
        </Link>
        <button
          type="button"
          className={`detail-shop-btn ${followed ? 'followed' : ''}`}
          onClick={() =>
            setFollowedShops((prev) =>
              followed ? prev.filter((id) => id !== shopId) : [...prev, shopId],
            )
          }
        >
          <Heart size={15} fill={followed ? 'currentColor' : 'none'} />
          {followed ? 'Đang theo dõi' : 'Theo dõi'}
        </button>
      </div>
    </section>
  );
}
