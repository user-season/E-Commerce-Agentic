import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { ShopDetailPage } from '../src/pages/PublicExtrasPages';

vi.mock('../src/hooks/useProducts', () => ({ PAGE_SIZE: 9, useProducts: () => seam.productState }));

const seam = vi.hoisted(() => ({ shopState: {} as Record<string, any>, productState: {} as Record<string, any> }));
vi.mock('../src/features/shop-search/hooks/usePublicShop', () => ({
  usePublicShop: () => seam.shopState,
}));
vi.mock('../src/app/providers/MarketplaceProvider', () => ({
  useMarketplace: () => ({ shops: [], publicProducts: [], categoryNamesById: {} }),
}));
vi.mock('../src/app/providers/ShopProvider', () => ({
  useShop: () => ({ followedShops: [], followedShopsLoading: false, toggleFollowShop: vi.fn() }),
}));

const shopId = '00000003-0000-0000-0004-000000000007';
const render = () => renderToStaticMarkup(
  <MemoryRouter initialEntries={[`/shops/${shopId}`]}><ShopDetailPage /></MemoryRouter>,
);

beforeEach(() => {
  seam.shopState = {
    shop: { id: shopId, name: 'Test Shop', description: 'Shop description', is_on_vacation: false },
    loading: false, error: null, refetch: vi.fn(),
  };
  seam.productState = { products: [], page: { items: [], page: 1, page_size: 9, total: 0, total_pages: 0 }, loading: false, error: null, refetch: vi.fn() };
});

describe('shop messaging entry', () => {
  it('places a prominent message link in the banner before the product list', () => {
    const html = render();
    expect(html).toContain('class="shop-banner-actions"');
    expect(html).toContain(`class="btn btn-dark" href="/account/messages?shopId=${shopId}"`);
    expect(html).toContain('Nhắn tin cho shop');
    expect(html.indexOf('Nhắn tin cho shop')).toBeLessThan(html.indexOf('Sản phẩm tại'));
    expect(html.match(/href="\/account\/messages\?/g)).toHaveLength(1);
    expect(html).toContain('Theo dõi cửa hàng');
  });

  it('keeps messaging available for a shop without products or a cached entry', () => {
    const html = render();
    expect(html).toContain('Gian hàng chưa đăng sản phẩm nào.');
    expect(html).toContain(`/account/messages?shopId=${shopId}`);
  });

  it('does not offer messaging while loading, on failure, or for a missing shop', () => {
    for (const state of [
      { shop: null, loading: true, error: null },
      { shop: null, loading: false, error: 'Không thể tải thông tin cửa hàng' },
      { shop: null, loading: false, error: null },
    ]) {
      seam.shopState = { ...state, refetch: vi.fn() };
      expect(render()).not.toContain('/account/messages');
    }
  });
});
