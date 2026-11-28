import { Link } from 'react-router';
import { ArrowRight, Store } from 'lucide-react';
import type { ShopRead } from '../../../lib/api/services/sellerService';
import { useShopSearch } from '../hooks/useShopSearch';
import { useErrorToast } from '../../../lib/toast';
import '../shop-search.css';

export function ShopSearchCard({ shop }: { shop: ShopRead }) {
  return (
    <article className="shop-search-card">
      <div className="shop-search-avatar" aria-hidden="true"><Store size={28} /></div>
      <div className="shop-search-info">
        <h3><Link to={`/shops/${shop.id}`}>{shop.name}</Link></h3>
        <p>{shop.description || 'Khám phá sản phẩm tại cửa hàng.'}</p>
        {shop.is_on_vacation && <small>Cửa hàng đang tạm nghỉ</small>}
        <Link className="mini-link" to={`/shops/${shop.id}`}>Xem cửa hàng <ArrowRight size={15} /></Link>
      </div>
    </article>
  );
}

export function ShopSearchResults({ query }: { query: string }) {
  const { data, loading, error, refetch } = useShopSearch(query, 1, 2, Boolean(query.trim()));
  useErrorToast(error, { id: 'shop-search-error' });
  if (!query.trim()) return null;
  return (
    <section className="shop-search-results" aria-label="Cửa hàng phù hợp">
      <div className="shop-search-heading">
        <div><h2>Cửa hàng phù hợp</h2>{data && <p>{data.total} cửa hàng cho “{query.trim()}”</p>}</div>
        <Link className="mini-link" to={`/shops?q=${encodeURIComponent(query.trim())}`}>
          Xem tất cả cửa hàng <ArrowRight size={16} />
        </Link>
      </div>
      {loading ? <p role="status">Đang tìm cửa hàng...</p>
        : error ? <div role="alert"><p>{error}</p><button type="button" onClick={refetch}>Thử lại</button></div>
        : data?.items.length ? <div className="shop-search-grid">{data.items.map((shop) => <ShopSearchCard key={shop.id} shop={shop} />)}</div>
        : <p>Không tìm thấy cửa hàng phù hợp.</p>}
    </section>
  );
}
