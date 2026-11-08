import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
const seam = vi.hoisted(() => ({ slots: [] as any[], cursor: 0, effects: [] as Array<() => void>,
  status: 'anonymous', products: [] as any[], getCart: vi.fn(), storage: new Map<string, string>(),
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
vi.mock('../src/app/providers/MarketplaceProvider', () => ({ useMarketplace: () => ({ products: seam.products, setProducts: vi.fn() }) }));
vi.mock('../src/app/providers/AuthProvider', () => ({ useAuth: () => ({ status: seam.status, user: { id: 'buyer' } }) }));
vi.mock('../src/lib/api', () => ({ ApiError: class extends Error {}, cartService: { getCart: () => seam.getCart() } }));
import { ShopProvider } from '../src/app/providers/ShopProvider';
const render = () => { seam.cursor = 0; const element = ShopProvider({ children: null }); seam.effects.splice(0).forEach((effect) => effect()); return element.props.value; };
const remount = () => { seam.slots = []; seam.effects = []; return render(); };
beforeEach(() => { seam.slots = []; seam.effects = []; seam.status = 'anonymous'; seam.storage = new Map(); seam.getCart.mockReset();
  seam.products = [{ id: 'product', name: 'Keyboard', price: 150000, variants: [{ id: 'sku', priceDelta: 0, stock: 10 }] }];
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
  it('keeps the cart usable when browser storage throws', async () => {
    vi.stubGlobal('localStorage', { getItem: () => { throw new Error('blocked'); }, setItem: () => { throw new Error('blocked'); } });
    await render().addItem('product', 1, 'sku'); expect(render().cartItems).toHaveLength(1);
  });
});
