import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { CartLine } from '../src/app/providers/ShopProvider';
import { ApiError } from '../src/lib/api/errors';

// Dependency-aware deterministic hook runner; no browser E2E claim.
const seam = vi.hoisted(() => ({ slots: [] as any[], cursor: 0,
  effects: [] as Array<() => void>, shop: {} as Record<string, any>,
  navigate: vi.fn(), checkout: vi.fn(), quote: vi.fn(), listAddresses: vi.fn(), account: 'buyer',
}));
vi.mock('react', () => ({
  useState(initial: any) { const i = seam.cursor++; if (!(i in seam.slots)) seam.slots[i] = typeof initial === 'function' ? initial() : initial;
    return [seam.slots[i], (next: any) => { seam.slots[i] = typeof next === 'function' ? next(seam.slots[i]) : next; }]; },
  useRef(initial: any) { const i = seam.cursor++; if (!(i in seam.slots)) seam.slots[i] = { current: initial }; return seam.slots[i]; },
  useMemo(calculate: () => any) { return calculate(); },
  useEffect(effect: () => any, deps: any[]) { const i = seam.cursor++; const previous = seam.slots[i];
    if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) {
      previous?.cleanup?.(); const state = { deps, cleanup: undefined as any }; seam.slots[i] = state;
      seam.effects.push(() => { state.cleanup = effect(); });
    }
  },
}));
vi.mock('react-router', () => ({ useNavigate: () => seam.navigate }));
vi.mock('../src/app/providers/ShopProvider', () => ({ useShop: () => seam.shop }));
vi.mock('../src/app/providers/AuthProvider', () => ({ useAuth: () => ({ user: { id: seam.account } }) }));
vi.mock('../src/lib/api', () => ({ ApiError,
  usersService: { listAddresses: (...args: any[]) => seam.listAddresses(...args) },
  ordersService: { checkout: (...args: any[]) => seam.checkout(...args), quoteCheckout: (...args: any[]) => seam.quote(...args) },
}));
import { useCheckout } from '../src/features/checkout/hooks/useCheckout';
const line = (price = 25): CartLine => ({ key: 'selected-id', cartItemId: 'selected-id', productId: 'product-id', variantId: 'variant-id', quantity: 1,
  product: { id: 'product-id', sellerId: 'shop-id', name: 'Real product' } as never,
  variant: { id: 'variant-id', label: 'M', stock: 2, priceDelta: 0 }, unitPrice: price, lineTotal: price });
const quote = (price = 25) => ({ quote_token: 'a'.repeat(64), total_amount: price, subtotal_amount: price, shipping_amount: 0,
  shipping_policy: 'FREE_SHIPPING', shops: [], lines: [{ cart_item_id: 'selected-id', quantity: 1, unit_price: price, total_amount: price }] });
const render = () => { seam.cursor = 0; const hook = useCheckout(); const effects = seam.effects.splice(0); effects.forEach((effect) => effect()); return hook; };
async function settle() { let hook = render(); for (let i = 0; i < 8; i++) { await Promise.resolve(); hook = render(); } return hook; }
beforeEach(() => {
  seam.slots = []; seam.cursor = 0; seam.effects = []; seam.account = 'buyer';
  seam.navigate.mockReset(); seam.checkout.mockReset(); seam.quote.mockReset(); seam.listAddresses.mockReset();
  seam.listAddresses.mockResolvedValue([{ id: 'address-id', is_default: true }]); seam.quote.mockResolvedValue(quote());
  seam.checkout.mockResolvedValue({ id: 'saved-order', total_amount: 25 });
  seam.shop = { selectedCheckoutLines: () => [line()], cartLoading: false, cartError: null, isServerCart: true,
    refreshCart: vi.fn().mockResolvedValue(undefined), clearSelectedCheckout: vi.fn(), notify: vi.fn() };
  const storage = new Map<string, string>();
  vi.stubGlobal('sessionStorage', { getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, value: string) => storage.set(key, value), removeItem: (key: string) => storage.delete(key) });
});

describe('checkout server quote and safe outcomes', () => {
  it('waits for hydration then loads a quote, not an empty snapshot', async () => {
    seam.shop.cartLoading = true; seam.shop.selectedCheckoutLines = () => [];
    let hook = await settle(); expect(hook.totals.quantity).toBe(0); expect(seam.quote).not.toHaveBeenCalled();
    seam.shop.cartLoading = false; seam.shop.selectedCheckoutLines = () => [line()];
    hook = await settle(); expect(hook.totals.quantity).toBe(1); expect(hook.canSubmit).toBe(true);
  });
  it('sends explicit selected IDs, server quote, final total and UUID retry key', async () => {
    const hook = await settle(); await hook.placeOrder();
    expect(seam.checkout).toHaveBeenCalledWith(expect.objectContaining({ address_id: 'address-id', payment_method: 'COD',
      cart_item_ids: ['selected-id'], expected_total: '25.00', quote_token: 'a'.repeat(64), idempotency_key: expect.any(String) }));
  });
  it('uses server line prices even when local cart prices are stale', async () => {
    seam.quote.mockResolvedValue(quote(250)); const hook = await settle();
    expect(hook.totals.total).toBe(250); expect(hook.totals.lines[0].unitPrice).toBe(250);
    await hook.placeOrder(); expect(seam.checkout).toHaveBeenCalledWith(expect.objectContaining({ expected_total: '250.00' }));
  });
  it('POST201 plus cart500 still opens the committed order', async () => {
    seam.shop.refreshCart.mockRejectedValue(new Error('cart500')); const hook = await settle(); await hook.placeOrder();
    expect(seam.navigate).toHaveBeenCalledWith('/orders/saved-order/success', { replace: true });
    expect(seam.shop.notify).toHaveBeenCalledOnce(); expect(render().error).toBe(''); expect(render().recovering).toBe(false);
  });
  it('price conflict refreshes the quote and needs a second explicit confirmation', async () => {
    seam.checkout.mockRejectedValueOnce(new ApiError(409, 'Product prices changed or quote expired'));
    seam.shop.refreshCart.mockImplementation(async () => { seam.shop.selectedCheckoutLines = () => [line(250)]; seam.quote.mockResolvedValue(quote(250)); });
    const hook = await settle(); await hook.placeOrder(); const updated = await settle();
    expect(updated.totals.total).toBe(250); expect(updated.error).toContain('thay đổi'); expect(seam.checkout).toHaveBeenCalledOnce();
    await updated.placeOrder(); expect(seam.checkout).toHaveBeenLastCalledWith(expect.objectContaining({ expected_total: '250.00' }));
  });
  it('keeps identical payload/key after lost POST response and empty cart/reload', async () => {
    seam.checkout.mockRejectedValueOnce(new TypeError('lost response')); let hook = await settle(); await hook.placeOrder();
    const original = seam.checkout.mock.calls[0][0]; expect(render().recovering).toBe(true);
    seam.shop.selectedCheckoutLines = () => []; seam.slots = []; // remount with durable per-account pending state
    hook = await settle(); expect(hook.recovering).toBe(true); await hook.placeOrder();
    expect(seam.checkout.mock.calls[1][0]).toEqual(original); expect(render().recovering).toBe(false);
  });
  it('does not leak another account pending request', async () => {
    seam.checkout.mockRejectedValueOnce(new Error('network')); const hook = await settle(); await hook.placeOrder();
    seam.account = 'other-buyer'; expect((await settle()).recovering).toBe(false);
  });
  it('prevents two immediate clicks before rerender', async () => {
    let resolve: (value: unknown) => void = () => undefined;
    seam.checkout.mockImplementation(() => new Promise((done) => { resolve = done; }));
    const hook = await settle(); const first = hook.placeOrder(); const second = hook.placeOrder();
    expect(seam.checkout).toHaveBeenCalledOnce(); resolve({ id: 'saved-order' }); await Promise.all([first, second]);
  });
  it('blocks submit while quote fails, loading, or SKU exceeds stock', async () => {
    seam.quote.mockRejectedValue(new Error('quote unavailable')); let hook = await settle(); await hook.placeOrder();
    expect(hook.canSubmit).toBe(false); expect(seam.checkout).not.toHaveBeenCalled();
    seam.quote.mockResolvedValue(quote()); hook.refreshQuote(); hook = await settle();
    seam.shop.cartLoading = true; await render().placeOrder(); expect(seam.checkout).not.toHaveBeenCalled();
    seam.shop.cartLoading = false; seam.shop.selectedCheckoutLines = () => [{ ...line(), quantity: 3 }];
    hook = await settle(); await hook.placeOrder(); expect(seam.checkout).not.toHaveBeenCalled(); expect(render().error).toContain('không đủ tồn');
  });
  it('does not label an inventory conflict as a price change', async () => {
    seam.checkout.mockRejectedValueOnce(new ApiError(409, 'Insufficient inventory for SKU SKU'));
    const hook = await settle(); await hook.placeOrder(); expect(render().error).toContain('Insufficient inventory');
    expect(render().error).not.toContain('Giá hoặc');
  });
});
