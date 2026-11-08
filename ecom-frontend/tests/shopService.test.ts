import { afterEach, describe, expect, it, vi } from 'vitest';
import { getShop, searchShops } from '../src/lib/api/services/shopService';

const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});
afterEach(() => vi.unstubAllGlobals());

describe('public shop HTTP contract', () => {
  it('sends the literal query and server pagination as URL parameters', async () => {
    const body = { items: [], total: 0, page: 2, page_size: 2, total_pages: 0 };
    const fetch = vi.fn().mockResolvedValue(response(body));
    vi.stubGlobal('fetch', fetch);
    expect(await searchShops({ search: 'A&B %_ Việt', page: 2, page_size: 2 })).toEqual(body);
    const url = new URL(String(fetch.mock.calls[0][0]), 'http://localhost');
    expect(url.pathname).toBe('/api/v1/shops/search');
    expect(url.searchParams.get('search')).toBe('A&B %_ Việt');
    expect(url.searchParams.get('page')).toBe('2');
    expect(url.searchParams.get('page_size')).toBe('2');
  });
  it('fetches an individual shop without relying on the list cache', async () => {
    const fetch = vi.fn().mockResolvedValue(response({ id: 'shop-id', name: 'Shop' }));
    vi.stubGlobal('fetch', fetch);
    expect((await getShop('shop-id')).name).toBe('Shop');
    expect(String(fetch.mock.calls[0][0])).toContain('/shops/shop-id');
  });
  it('propagates API failures instead of converting them into empty search results', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({ detail: 'Unavailable' }, 503)));
    await expect(searchShops({ search: 'shop' })).rejects.toMatchObject({ status: 503 });
  });
});
