import { type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router';
import { ShopSearchCard } from '../features/shop-search/components/ShopSearchResults';
import { useShopSearch } from '../features/shop-search/hooks/useShopSearch';
import { ListingPagination } from '../features/product-listing/components/ListingPagination';
import { useErrorToast } from '../lib/toast';

export default function ShopListingPage() {
  const [params, setParams] = useSearchParams();
  const query = params.get('q') || '';
  const requested = Number(params.get('page') || 1);
  const page = Number.isSafeInteger(requested) && requested > 0 ? requested : 1;
  const { data, loading, error, refetch } = useShopSearch(query, page);
  useErrorToast(error, { id: 'shop-listing-error' });
  const search = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const term = String(new FormData(event.currentTarget).get('q') || '').trim();
    setParams(term ? { q: term } : {});
  };
  return (
    <main className="container shop-listing-page">
      <Link to={`/products${query ? `?q=${encodeURIComponent(query)}` : ''}`}>← Quay lại sản phẩm</Link>
      <h1>{query.trim() ? `Cửa hàng phù hợp với “${query.trim()}”` : 'Tất cả cửa hàng'}</h1>
      <form className="shop-search-form" onSubmit={search} key={query}>
        <input name="q" aria-label="Tìm kiếm cửa hàng" placeholder="Nhập tên cửa hàng..." defaultValue={query} maxLength={200} />
        <button className="btn btn-dark" type="submit">Tìm kiếm</button>
      </form>
      {loading ? <p role="status">Đang tìm cửa hàng...</p>
        : error ? <div role="alert"><p>{error}</p><button type="button" onClick={refetch}>Thử lại</button></div>
        : <>
          <p>{data?.total ?? 0} cửa hàng</p>
          {data?.items.length ? <div className="shop-search-grid">{data.items.map((shop) => <ShopSearchCard key={shop.id} shop={shop} />)}</div>
            : <p>Không tìm thấy cửa hàng phù hợp. Hãy thử tên khác.</p>}
          <ListingPagination page={page} pages={data?.total_pages ?? 0} onChange={(nextPage) => {
            const next = new URLSearchParams(params);
            next.set('page', String(nextPage));
            setParams(next);
          }} />
        </>}
    </main>
  );
}
