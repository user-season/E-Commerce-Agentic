import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
vi.mock('react-router', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router')>();
  return { ...actual, useParams: () => ({ shopId: seam.shopId }), useSearchParams: () => [seam.searchParams, seam.setSearchParams] };
});
import { ShopSearchResults } from '../src/features/shop-search/components/ShopSearchResults';
import ShopListingPage from '../src/pages/ShopListingPage';
import ProductListingPage from '../src/pages/ProductListingPage';
import { ShopDetailPage } from '../src/pages/PublicExtrasPages';

const seam = vi.hoisted(() => ({
  state: {} as Record<string, any>, publicShop: {} as Record<string, any>,
  productState: {} as Record<string, any>, productsRequest: vi.fn(), shopId: 'shop-1', searchParams: new URLSearchParams(), setSearchParams: vi.fn(),
  query: 'NAOH', search: vi.fn(),
}));
vi.mock('../src/features/shop-search/hooks/useShopSearch', () => ({ useShopSearch: (...args: unknown[]) => {
  seam.search(...args); return seam.state;
} }));
vi.mock('../src/features/shop-search/hooks/usePublicShop', () => ({ usePublicShop: () => seam.publicShop }));
vi.mock('../src/hooks/useProducts', () => ({ PAGE_SIZE: 9, useProducts: (...args: unknown[]) => { seam.productsRequest(...args); return seam.productState; } }));
vi.mock('../src/features/product-listing/hooks/useProductListing', () => ({ useProductListing: () => ({
  filters: { query: seam.query, categories: [], brands: [], shops: [] },
  visibleProducts: [], total: 0, page: 1, totalPages: 0, categories: [], loading: false,
  error: null, update: vi.fn(), updateCategory: vi.fn(), clear: vi.fn(), refetch: vi.fn(),
}) }));
vi.mock('../src/features/product-listing/components/FilterSidebar', () => ({ FilterSidebar: () => null }));
vi.mock('../src/app/providers/MarketplaceProvider', () => ({ useMarketplace: () => ({
  shops: [], publicProducts: [], categoryNamesById: {},
}) }));
vi.mock('../src/app/providers/ShopProvider', () => ({ useShop: () => ({ wishlist: [], toggleWishlist: vi.fn(), addItem: vi.fn(), followedShops: [], followedShopsLoading: false, toggleFollowShop: vi.fn() }) }));

const shops = [1, 2].map((id) => ({ id: `shop-${id}`, owner_id: 'owner', name: `NAOH Shop ${id}`, slug: `shop-${id}`,
  description: `Actual shop description ${id}`, status: 'active', is_on_vacation: false }));
const product = { id: 'later-product', slug: 'later-product', name: 'Later product', category: 'Tools', brand: 'Shop', image: '', gallery: [], price: 100, rating: 0, reviews: 0, createdAt: '', sellerId: 'later-shop', description: '', highlights: [], specifications: [], variants: [], summaryOnly: true };
const render = (node: React.ReactNode, path = '/products?q=NAOH') => {
  const router = new URL(path, 'http://localhost');
  seam.searchParams = new URLSearchParams(router.search);
  seam.shopId = router.pathname.startsWith('/shops/') ? router.pathname.split('/')[2] : 'shop-1';
  return renderToStaticMarkup(<MemoryRouter initialEntries={[path]}>{node}</MemoryRouter>);
};
beforeEach(() => {
  seam.query = 'NAOH'; seam.search.mockReset(); seam.shopId = 'shop-1'; seam.searchParams = new URLSearchParams(); seam.setSearchParams.mockReset().mockImplementation((next: URLSearchParams) => { seam.searchParams = next; });
  seam.state = { data: { items: shops, total: 5, page: 1, page_size: 2, total_pages: 3 }, loading: false, error: null, refetch: vi.fn() };
  seam.publicShop = { shop: shops[0], loading: false, error: null, refetch: vi.fn() };
  seam.productState = { products: [], page: { items: [], page: 1, page_size: 9, total: 0, total_pages: 0 }, loading: false, error: null, refetch: vi.fn() };
  seam.productsRequest.mockReset();
});

describe('combined product and shop search presentation', () => {
  it('shows two shop cards and view-all link even when no products match', () => {
    const html = render(<ProductListingPage />);
    expect(seam.search).toHaveBeenCalledWith('NAOH', 1, 2, true);
    expect(html.match(/class="shop-search-card"/g)).toHaveLength(2);
    expect(html).toContain('NAOH Shop 1'); expect(html).toContain('NAOH Shop 2');
    expect(html).toContain('5 cửa hàng'); expect(html).toContain('href="/shops?q=NAOH"');
    expect(html).toContain('Xem tất cả cửa hàng'); expect(html).toContain('Không tìm thấy sản phẩm phù hợp');
    expect(html).toContain('href="/shops/shop-1"');
    expect(html.indexOf('Cửa hàng phù hợp')).toBeLessThan(html.indexOf('Không tìm thấy sản phẩm'));
  });
  it('does not display the shop section on an unfiltered product listing', () => {
    expect(render(<ShopSearchResults query="   " />)).not.toContain('Cửa hàng phù hợp');
    expect(seam.search).toHaveBeenCalledWith('   ', 1, 2, false);
  });
  it('preserves special characters in the view-all search link', () => {
    expect(render(<ShopSearchResults query="A&B Việt" />)).toContain('/shops?q=A%26B%20Vi%E1%BB%87t');
  });
  it('distinguishes loading, errors, and no matching shops', () => {
    seam.state = { ...seam.state, loading: true, data: null };
    expect(render(<ShopSearchResults query="NAOH" />)).toContain('Đang tìm cửa hàng');
    seam.state = { ...seam.state, loading: false, error: 'Không thể tải cửa hàng' };
    const failure = render(<ShopSearchResults query="NAOH" />);
    expect(failure).toContain('role="alert"'); expect(failure).toContain('Thử lại');
    expect(failure).not.toContain('Không tìm thấy cửa hàng phù hợp');
    seam.state = { ...seam.state, error: null, data: { items: [], total: 0 } };
    expect(render(<ShopSearchResults query="NAOH" />)).toContain('Không tìm thấy cửa hàng phù hợp');
  });
  it('view-all uses the URL query and page with independent shop pagination', () => {
    const html = render(<ShopListingPage />, '/shops?q=NAOH&page=2');
    expect(seam.search).toHaveBeenCalledWith('NAOH', 2);
    expect(html).toContain('NAOH Shop 1'); expect(html).toContain('name="q"');
    expect(html).toContain('/products?q=NAOH');
  });
  it('shop detail renders the fetched shop even when absent from the cached first page', () => {
    const html = render(<ShopDetailPage />, '/shops/shop-1');
    expect(html).toContain('NAOH Shop 1'); expect(html).toContain('Actual shop description 1');
    expect(html).not.toContain('Không tìm thấy gian hàng');
  });
  it('does not mistake a pending or failed shop detail request for a missing shop', () => {
    seam.publicShop = { shop: null, loading: true, error: null };
    expect(render(<ShopDetailPage />)).toContain('Đang tải cửa hàng');
    seam.publicShop = { shop: null, loading: false, error: 'Không thể tải thông tin cửa hàng' };
    const html = render(<ShopDetailPage />); expect(html).toContain('Thử lại');
    expect(html).not.toContain('Không tìm thấy gian hàng');
  });
  it('loads the selected shop page and reports its server total, not the startup cache', () => {
    seam.shopId = 'later-shop'; seam.searchParams = new URLSearchParams('page=2');
    seam.publicShop = { shop: { ...shops[0], id: 'later-shop' }, loading: false, error: null, refetch: vi.fn() };
    seam.productState = { products: [product],
      page: { items: [], page: 2, page_size: 9, total: 14, total_pages: 2 }, loading: false, error: null, refetch: vi.fn() };
    const html = render(<ShopDetailPage />, '/shops/later-shop?page=2');
    expect(seam.productsRequest).toHaveBeenCalledWith({ shop_id: 'later-shop', page: 2, page_size: 9 });
    expect(html).toContain('14 sản phẩm');
    expect(html).toContain('aria-current="page">2</button>');
  });
  it('shows shop product loading, request failure, and empty states without hiding the banner', () => {
    seam.productState = { products: [], page: null, loading: true, error: null, refetch: vi.fn() };
    const loading = render(<ShopDetailPage />, '/shops/shop-1');
    expect(loading).toContain('Đang tải sản phẩm');
    expect(loading).toContain('Nhắn tin cho shop');

    seam.productState = { products: [], page: null, loading: false, error: 'Catalog unavailable', refetch: vi.fn() };
    const failure = render(<ShopDetailPage />, '/shops/shop-1');
    expect(failure).toContain('Catalog unavailable');
    expect(failure).toContain('Thử lại');
    expect(failure).toContain('Nhắn tin cho shop');

    seam.productState = { products: [], page: { items: [], page: 1, page_size: 9, total: 0, total_pages: 0 }, loading: false, error: null, refetch: vi.fn() };
    expect(render(<ShopDetailPage />, '/shops/shop-1')).toContain('Gian hàng chưa đăng sản phẩm nào.');
  });
});
