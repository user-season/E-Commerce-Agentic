import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
const seam = vi.hoisted(() => ({ slots: [] as any[], cursor: 0, effects: [] as Array<() => void>,
  status: 'anonymous', account: 'buyer', products: [] as any[], ensureProducts: vi.fn(), detail: vi.fn(), getCart: vi.fn(), listWishlist: vi.fn(), addWishlist: vi.fn(), removeWishlist: vi.fn(), listFollowedShops: vi.fn(), followShop: vi.fn(), unfollowShop: vi.fn(), storage: new Map<string, string>(),
}));
vi.mock('react', async (original) => ({ ...await original<typeof import('react')>(),
  useState(initial: any) { const i = seam.cursor++; if (!(i in seam.slots)) seam.slots[i] = typeof initial === 'function' ? initial() : initial;
    return [seam.slots[i], (next: any) => { seam.slots[i] = typeof next === 'function' ? next(seam.slots[i]) : next; }]; },
  useRef(initial: any) { const i = seam.cursor++; if (!(i in seam.slots)) seam.slots[i] = { current: initial }; return seam.slots[i]; },
  useMemo: (fn: () => any) => fn(), useCallback: (fn: any) => fn,
  useEffect(effect: () => any, deps: any[]) { const i = seam.cursor++; const previous = seam.slots[i];
    if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) {
      previous?.cleanup?.(); const state = { deps, cleanup: undefined as any }; seam.slots[i] = state;
      seam.effects.push(() => { state.cleanup = effect(); });
    }
  },
}));
vi.mock('../src/app/providers/MarketplaceProvider', () => ({ useMarketplace: () => ({ products: seam.products, ensureProducts: seam.ensureProducts, setProducts: vi.fn() }) }));
vi.mock('../src/app/providers/AuthProvider', () => ({ useAuth: () => ({ status: seam.status, user: { id: seam.account } }) }));
vi.mock('../src/lib/api', () => ({ ApiError: class extends Error {}, catalogService: { getProduct: (id: string) => seam.detail(id) }, cartService: { getCart: () => seam.getCart() }, usersService: { listWishlist: () => seam.listWishlist(), addWishlist: (id: string) => seam.addWishlist(id), removeWishlist: (id: string) => seam.removeWishlist(id), listFollowedShops: () => seam.listFollowedShops(), followShop: (id: string) => seam.followShop(id), unfollowShop: (id: string) => seam.unfollowShop(id) } }));
import { ShopProvider } from '../src/app/providers/ShopProvider';
const render = () => { seam.cursor = 0; const element = ShopProvider({ children: null }); seam.effects.splice(0).forEach((effect) => effect()); return element.props.value; };
const remount = () => { seam.slots = []; seam.effects = []; return render(); };
beforeEach(() => { seam.slots = []; seam.effects = []; seam.status = 'anonymous'; seam.account = 'buyer'; seam.storage = new Map(); seam.getCart.mockReset().mockResolvedValue({ items: [], total: 0 }); seam.listWishlist.mockReset().mockResolvedValue([]); seam.addWishlist.mockReset().mockResolvedValue(undefined); seam.removeWishlist.mockReset().mockResolvedValue(undefined); seam.listFollowedShops.mockReset().mockResolvedValue([]); seam.followShop.mockReset().mockResolvedValue(undefined); seam.unfollowShop.mockReset().mockResolvedValue(undefined);
  seam.products = [{ id: 'product', name: 'Keyboard', price: 150000, variants: [{ id: 'sku', priceDelta: 0, stock: 10 }] }]; seam.ensureProducts.mockReset().mockImplementation(async (ids: Array<string | number>) => { if (!seam.products.some((item) => item.id === ids[0])) seam.products = [{ id: 'product', name: 'Keyboard', price: 150000, variants: [{ id: 'sku', priceDelta: 0, stock: 10 }] }]; });
  seam.detail.mockReset().mockResolvedValue({ id: 'product', slug: 'keyboard', name: 'Keyboard', category_id: 'category', shop_id: 'shop', shop_name: 'Shop', min_price: 150000, average_rating: 0, review_count: 0, sold_count: 0, thumbnail_url: null, description: null, variants: [{ id: 'sku', product_id: 'product', sku: 'SKU', price: 150000, attributes: {}, is_active: true, available_quantity: 10 }], images: [] });
  vi.stubGlobal('localStorage', { getItem: (key: string) => seam.storage.get(key) ?? null, setItem: (key: string, value: string) => seam.storage.set(key, value) });
  vi.stubGlobal('sessionStorage', { getItem: () => null });
  vi.stubGlobal('window', { setTimeout: vi.fn(), clearTimeout: vi.fn() });
});
afterEach(() => vi.unstubAllGlobals());

describe('guest cart persistence', () => {
  it('persists add, quantity update, removal and clear across remounts', async () => {
    await render().addItem('product', 1, 'sku'); render();
    let cart = remount(); expect(cart.cartItems).toEqual([{ productId: 'product', variantId: 'sku', quantity: 1 }]);
    await cart.setQuantity('product::sku', 3); render(); cart = remount();
    expect(cart.cartItems[0].quantity).toBe(3);
    await cart.removeItems(['product::sku']); render(); expect(remount().cartItems).toEqual([]);
    await render().addItem('product', 1, 'sku'); render(); await render().clearCart(); render();
    expect(remount().cartItems).toEqual([]);
  });
  it('never overwrites the guest snapshot with authenticated server lines', async () => {
    await render().addItem('product', 2, 'sku'); render(); const guest = seam.storage.get('naoh:cart:v1');
    seam.status = 'authenticated'; seam.getCart.mockResolvedValue({ items: [], total: 0 }); render();
    for (let i = 0; i < 6; i++) await Promise.resolve(); render();
    expect(seam.storage.get('naoh:cart:v1')).toBe(guest);
    seam.status = 'anonymous'; expect(remount().cartItems[0].quantity).toBe(2);
  });
  it('loads saved guest-cart products on demand when absent from the initial catalog', async () => {
    seam.products = [];
    seam.storage.set('naoh:cart:v1', JSON.stringify([{ productId: 'product', variantId: 'sku', quantity: 2 }]));

    const cart = render();
    expect(cart.cartLines).toEqual([]);
    await Promise.resolve();
    await Promise.resolve();
    const loaded = render();

    expect(seam.ensureProducts).toHaveBeenCalledExactlyOnceWith(['product']);
    expect(loaded.cartLines).toHaveLength(1);
    expect(loaded.cartLines[0]).toMatchObject({ productId: 'product', variantId: 'sku', quantity: 2, product: { name: 'Keyboard' } });
  });
  it('keeps the cart usable when browser storage throws', async () => {
    vi.stubGlobal('localStorage', { getItem: () => { throw new Error('blocked'); }, setItem: () => { throw new Error('blocked'); }, removeItem: () => { throw new Error('blocked'); } });
    await render().addItem('product', 1, 'sku'); expect(render().cartItems).toHaveLength(1);
  });
  it('loads and changes favorites through the authenticated account API', async () => {
    seam.status = 'authenticated';
    seam.listWishlist.mockResolvedValue(['product']);
    const shop = render();
    for (let i = 0; i < 4; i++) await Promise.resolve();
    expect(render().wishlist).toEqual(['product']);
    await render().toggleWishlist('product');
    expect(seam.removeWishlist).toHaveBeenCalledWith('product');
    expect(render().wishlist).toEqual([]);
    await render().toggleWishlist('another');
    expect(seam.addWishlist).toHaveBeenCalledWith('another');
    expect(render().wishlist).toEqual(['another']);
    expect(shop.wishlist).toEqual([]);
  });
  it('does not expose a previous account wishlist while a new account is loading', async () => {
    seam.status = 'authenticated';
    seam.listWishlist.mockResolvedValue(['first']);
    render();
    for (let i = 0; i < 4; i++) await Promise.resolve();
    expect(render().wishlist).toEqual(['first']);
    seam.account = 'second';
    seam.listWishlist.mockResolvedValue(['second']);
    expect(render().wishlist).toEqual([]);
    for (let i = 0; i < 4; i++) await Promise.resolve();
    expect(render().wishlist).toEqual(['second']);
    seam.status = 'anonymous';
    expect(render().wishlist).toEqual([]);
  });
});
