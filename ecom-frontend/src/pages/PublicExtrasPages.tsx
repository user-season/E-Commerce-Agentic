import { useEffect, useMemo } from 'react';
import { Link, useParams, useSearchParams } from 'react-router';
import { Store, Heart, MessageCircle } from 'lucide-react';
import { useMarketplace } from '../app/providers/MarketplaceProvider';
import { useShop } from '../app/providers/ShopProvider';
import { mapListingSummary } from '../app/providers/marketplaceCatalog';
import { ProductCard } from '../components/product/ProductCard';
import { usePublicShop } from '../features/shop-search/hooks/usePublicShop';
import { useShopProducts } from '../features/shop-search/hooks/useShopProducts';
import { ListingPagination } from '../features/product-listing/components/ListingPagination';
import { useErrorToast } from '../lib/toast';

export function ShopDetailPage() {
  const { shopId } = useParams();
  const m = useMarketplace();
  const shopCtx = useShop();
  const [params, setParams] = useSearchParams();
  const requestedPage = Number(params.get('page') || 1);
  const page = Number.isSafeInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;
  const { products: summaries, total, totalPages, loading: productsLoading, error: productsError, refetch: refetchProducts } = useShopProducts(shopId, page);
  const products = useMemo(() => {
    const categoryNames = new Map(Object.entries(m.categoryNamesById));
    return summaries.map((summary) => mapListingSummary(summary, categoryNames));
  }, [summaries, m.categoryNamesById]);
  const { shop, loading, error, refetch } = usePublicShop(shopId);
  useErrorToast(error, { id: 'public-shop-error' });
  useErrorToast(productsError, { id: 'public-shop-products-error' });

  useEffect(() => {
    if (totalPages > 0 && page > totalPages) {
      const next = new URLSearchParams(params);
      next.set('page', String(totalPages));
      setParams(next, { replace: true });
    }
  }, [page, params, setParams, totalPages]);

  if (loading) return <main className="container public-extra"><p role="status">Đang tải cửa hàng...</p></main>;
  if (error) return <main className="container public-extra"><div role="alert"><p>{error}</p><button type="button" onClick={refetch}>Thử lại</button></div></main>;
  const savedShop = m.shops.find((item) => item.id === shopId);

  if (!shop) {
    return (
      <main className="container public-extra">
        <h1>Không tìm thấy gian hàng</h1>
        <p>Gian hàng không tồn tại hoặc hiện không hoạt động.</p>
        <Link to="/products" className="btn btn-dark" style={{ marginTop: 16, display: 'inline-block' }}>
          Quay lại danh sách sản phẩm
        </Link>
      </main>
    );
  }

  const followed = shopCtx.followedShops.includes(shop.id);

  return (
    <main className="container public-extra">
      <div className="shop-banner">
        <div className="shop-avatar">
          <Store size={37} />
        </div>
        <div>
          <span className="eyebrow">CỬA HÀNG NAOH</span>
          <h1>{shop.name}</h1>
          <p>{shop.description || 'Chưa có mô tả gian hàng.'}</p>
          <small>{total} sản phẩm{shop.is_on_vacation ? ' · Cửa hàng đang tạm nghỉ' : ''}</small>
        </div>
        <div className="shop-banner-actions">
          <Link
            className="btn btn-dark"
            to={`/account/messages?shopId=${encodeURIComponent(shop.id)}`}
          >
            <MessageCircle size={16} aria-hidden="true" />
            Nhắn tin cho shop
          </Link>
          <button
            className="btn btn-outline"
            type="button"
            onClick={() => void shopCtx.toggleFollowShop(shop.id, shop.name)}
          >
            <Heart size={16} aria-hidden="true" fill={followed ? 'currentColor' : 'none'} />
            {followed ? 'Đang theo dõi' : 'Theo dõi cửa hàng'}
          </button>
        </div>
      </div>

      {savedShop?.policy && (
        <div className="workspace-card">
          <h3>Chính sách cửa hàng</h3>
          <p>{savedShop.policy}</p>
        </div>
      )}

      <h2>Sản phẩm tại {shop.name}</h2>
      {productsLoading ? (
        <p role="status" style={{ padding: '24px 0', color: 'var(--text-secondary)' }}>Đang tải sản phẩm...</p>
      ) : productsError ? (
        <div role="alert" style={{ padding: '24px 0', color: 'var(--text-secondary)' }}>
          <p>{productsError}</p>
          <button type="button" onClick={refetchProducts}>Thử lại</button>
        </div>
      ) : products.length === 0 ? (
        <p style={{ padding: '24px 0', color: 'var(--text-secondary)' }}>
          Gian hàng chưa đăng sản phẩm nào.
        </p>
      ) : (
        <>
          <div className="product-grid">
            {products.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
          <ListingPagination page={page} pages={totalPages} onChange={(nextPage) => {
            const next = new URLSearchParams(params);
            next.set('page', String(nextPage));
            setParams(next);
          }} />
        </>
      )}
    </main>
  );
}
