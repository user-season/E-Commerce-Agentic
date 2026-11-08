import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { ShopPage } from '../src/lib/api/services/shopService';

const seam = vi.hoisted(() => ({
  slots: [] as unknown[], cursor: 0, effects: [] as Array<() => void>, search: vi.fn(),
}));
vi.mock('react', () => ({
  useState(initial: unknown) {
    const index = seam.cursor++;
    if (!(index in seam.slots)) seam.slots[index] = initial;
    return [seam.slots[index], (next: unknown) => {
      seam.slots[index] = typeof next === 'function' ? next(seam.slots[index]) : next;
    }];
  },
  useEffect(effect: () => void | (() => void), deps: unknown[]) {
    const index = seam.cursor++;
    const previous = seam.slots[index] as { deps: unknown[]; cleanup?: () => void } | undefined;
    if (!previous || deps.some((value, i) => !Object.is(value, previous.deps[i]))) {
      previous?.cleanup?.();
      const state = { deps, cleanup: undefined as (() => void) | undefined };
      seam.slots[index] = state;
      seam.effects.push(() => { state.cleanup = effect() || undefined; });
    }
  },
}));
vi.mock('../src/lib/api/services/shopService', () => ({ searchShops: (...args: unknown[]) => seam.search(...args) }));
import { useShopSearch } from '../src/features/shop-search/hooks/useShopSearch';
const page = (name: string): ShopPage => ({ items: [{ id: name, owner_id: 'owner', name, slug: name, status: 'active', is_on_vacation: false }],
  page: 1, page_size: 2, total: 1, total_pages: 1 });
function deferred<T>() {
  let resolve!: (data: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}
const render = (query = 'shop', currentPage = 1, enabled = true) => {
  seam.cursor = 0;
  const state = useShopSearch(query, currentPage, 2, enabled);
  seam.effects.splice(0).forEach((effect) => effect());
  return state;
};
const settle = async () => { for (let i = 0; i < 6; i++) await Promise.resolve(); };
beforeEach(() => { seam.slots = []; seam.cursor = 0; seam.effects = []; seam.search.mockReset(); });
afterEach(() => vi.unstubAllGlobals());

describe('shop search request lifecycle', () => {
  it('does not request shops when the preview is disabled', () => {
    render('', 1, false); expect(seam.search).not.toHaveBeenCalled();
  });
  it('trims query and requests only two preview shops', async () => {
    seam.search.mockResolvedValue(page('Saved'));
    render('  shop  '); await settle();
    expect(seam.search).toHaveBeenCalledWith({ search: 'shop', page: 1, page_size: 2 });
    expect(render('  shop  ').data?.items[0].name).toBe('Saved');
  });
  it('clears stale results immediately and ignores responses for older searches', async () => {
    const first = deferred<ShopPage>(); const second = deferred<ShopPage>();
    seam.search.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    render('first');
    expect(render('second').data).toBeNull();
    second.resolve(page('second')); await settle();
    expect(render('second').data?.items[0].name).toBe('second');
    first.resolve(page('first')); await settle();
    expect(render('second').data?.items[0].name).toBe('second');
  });
  it('changes page and exposes retry after a failed request', async () => {
    seam.search.mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce(page('Recovered'));
    render('shop', 2); await settle();
    const failed = render('shop', 2); expect(failed.error).toContain('Không thể tải');
    failed.refetch(); render('shop', 2); await settle();
    expect(render('shop', 2).data?.items[0].name).toBe('Recovered');
    expect(seam.search).toHaveBeenCalledTimes(2);
    expect(seam.search).toHaveBeenLastCalledWith({ search: 'shop', page: 2, page_size: 2 });
  });
});
