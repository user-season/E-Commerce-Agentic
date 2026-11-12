import { beforeEach, describe, expect, it, vi } from 'vitest';
import { finalPrice } from '../src/data/store';

// Same dependency-aware deterministic hook seam as checkoutHook.test.ts.
const seam = vi.hoisted(() => ({ slots: [] as any[], cursor: 0, effects: [] as Array<() => void>,
  categories: vi.fn(), refetchProducts: vi.fn(), params: new URLSearchParams(), summaries: [] as any[],
}));
vi.mock('react', () => ({
  useState(initial: any) { const i = seam.cursor++; if (!(i in seam.slots)) seam.slots[i] = typeof initial === 'function' ? initial() : initial;
    return [seam.slots[i], (next: any) => { seam.slots[i] = typeof next === 'function' ? next(seam.slots[i]) : next; }]; },
  useMemo(calculate: () => any) { return calculate(); },
  useEffect(effect: () => any, deps: any[]) { const i = seam.cursor++; const previous = seam.slots[i];
    if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) {
      previous?.cleanup?.(); const state = { deps, cleanup: undefined as any }; seam.slots[i] = state;
      seam.effects.push(() => { state.cleanup = effect(); });
    }
  },
}));
vi.mock('react-router', () => ({ useSearchParams: () => [seam.params, vi.fn()] }));
vi.mock('../src/lib/api', () => ({ catalogService: { listCategories: () => seam.categories() } }));
vi.mock('../src/hooks/useProducts', () => ({ PAGE_SIZE: 9, useProducts: () => ({ products: seam.summaries,
  page: null, loading: false, error: null, refetch: seam.refetchProducts }) }));
import { useProductListing } from '../src/features/product-listing/hooks/useProductListing';
const render = () => { seam.cursor = 0; const hook = useProductListing(); seam.effects.splice(0).forEach((effect) => effect()); return hook; };
async function settle() { for (let i = 0; i < 6; i++) await Promise.resolve(); return render(); }
beforeEach(() => { seam.slots = []; seam.effects = []; seam.cursor = 0; seam.params = new URLSearchParams();
  seam.categories.mockReset().mockResolvedValue([]); seam.refetchProducts.mockReset(); seam.summaries = []; });

describe('listing selected SKU price and retry', () => {
  it('shows and carts the selected 150000 SKU rather than an unavailable 100000 minimum', async () => {
    seam.summaries = [{ id: 'product', slug: 'product', name: 'Keyboard', shop_name: 'Shop', shop_id: 'shop', category_id: 'category', min_price: 100000, average_rating: 4.5, review_count: 12, sold_count: 34,
      thumbnail_url: null, selected_variant: { id: 'available', sku: 'SKU', price: 150000, available_quantity: 4, attributes: {} } }];
    render(); const product = (await settle()).visibleProducts[0];
    expect(product.price).toBe(150000); expect(finalPrice(product, 'available')).toBe(150000);
    expect(product.rating).toBe(4.5); expect(product.reviews).toBe(12);
    expect(product.variants[0].stock).toBe(4);
  });
  it('retries categories and products after category failure, then clears the page error', async () => {
    seam.categories.mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce([{ id: 'category', slug: 'keyboards', name: 'Keyboards' }]);
    render(); const failed = await settle(); expect(failed.error).toContain('danh mục');
    failed.refetch(); render(); const recovered = await settle();
    expect(seam.categories).toHaveBeenCalledTimes(2); expect(seam.refetchProducts).toHaveBeenCalledOnce();
    expect(recovered.error).toBeNull(); expect(recovered.categories[0].name).toBe('Keyboards');
  });
});
