import { beforeEach, describe, expect, it, vi } from 'vitest';

const seam = vi.hoisted(() => ({
  slots: [] as any[],
  cursor: 0,
  effects: [] as Array<() => void>,
  listReviews: vi.fn(),
}));

vi.mock('react', () => ({
  useState(initial: any) {
    const index = seam.cursor++;
    if (!(index in seam.slots)) seam.slots[index] = typeof initial === 'function' ? initial() : initial;
    return [seam.slots[index], (next: any) => {
      seam.slots[index] = typeof next === 'function' ? next(seam.slots[index]) : next;
    }];
  },
  useEffect(effect: () => any, deps: any[]) {
    const index = seam.cursor++;
    const previous = seam.slots[index];
    if (!previous || deps.some((value, item) => !Object.is(value, previous.deps[item]))) {
      previous?.cleanup?.();
      const effectState = { deps, cleanup: undefined as any };
      seam.slots[index] = effectState;
      seam.effects.push(() => { effectState.cleanup = effect(); });
    }
  },
}));
vi.mock('../src/lib/api/services/reviewsService', () => ({ listProductReviews: seam.listReviews }));

import { useProductReviews } from '../src/features/reviews/useProductReviews';

function render(productId: string | undefined) {
  seam.cursor = 0;
  seam.effects = [];
  const state = useProductReviews(productId);
  seam.effects.splice(0).forEach((effect) => effect());
  return state;
}

function page(comment: string) {
  return {
    average_rating: 5, review_count: 1,
    items: [{ rating: 5, comment, created_at: '2026-01-01T00:00:00Z' }],
    page: 1, page_size: 10, total: 1, total_pages: 1,
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

beforeEach(() => {
  seam.slots = [];
  seam.cursor = 0;
  seam.effects = [];
  seam.listReviews.mockReset();
});

describe('product review pagination hook', () => {
  it('starts a new product on page one and ignores the previous product response', async () => {
    const previousPage = deferred<ReturnType<typeof page>>();
    seam.listReviews.mockImplementation((productId: string, pageNumber: number) => {
      if (productId === 'product-a' && pageNumber === 2) return previousPage.promise;
      return Promise.resolve(page(productId));
    });

    render('product-a');
    await Promise.resolve();
    let state = render('product-a');
    state.setPage(2);
    render('product-a');

    state = render('product-b');
    expect(seam.listReviews).toHaveBeenLastCalledWith('product-b', 1);
    await Promise.resolve();
    state = render('product-b');
    expect(state.page).toBe(1);
    expect(state.reviews[0].comment).toBe('product-b');

    previousPage.resolve(page('stale product-a page'));
    await Promise.resolve();
    state = render('product-b');
    expect(state.reviews[0].comment).toBe('product-b');
  });
});
