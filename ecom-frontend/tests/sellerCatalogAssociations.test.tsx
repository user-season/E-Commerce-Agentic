import { beforeEach, describe, expect, it, vi } from 'vitest';
import { SellerReviewsWorkspace } from '../src/features/reviews/SellerReviewsWorkspace';

const seam = vi.hoisted(() => ({
  slots: [] as any[],
  cursor: 0,
  effects: [] as Array<() => void>,
  listSellerReviews: vi.fn(),
  replySellerReview: vi.fn(),
}));
vi.mock('react', async (original) => ({ ...await original<typeof import('react')>(),
  useState(initial: any) { const i = seam.cursor++; if (!(i in seam.slots)) seam.slots[i] = typeof initial === 'function' ? initial() : initial; return [seam.slots[i], (next: any) => { seam.slots[i] = typeof next === 'function' ? next(seam.slots[i]) : next; }]; },
  useEffect(effect: () => any, deps: any[]) { const i = seam.cursor++; const previous = seam.slots[i]; if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) { previous?.cleanup?.(); const state = { deps, cleanup: undefined as any }; seam.slots[i] = state; seam.effects.push(() => { state.cleanup = effect(); }); } },
}));
vi.mock('react-router', () => ({ Link: 'a' }));
vi.mock('../src/lib/api', () => ({
  ApiError: class extends Error {},
  sellerService: { getMyShops: vi.fn().mockResolvedValue([{ id: 'seller-shop', name: 'Shop' }]) },
  reviewsService: {
    listSellerReviews: (...args: any[]) => seam.listSellerReviews(...args),
    replySellerReview: (...args: any[]) => seam.replySellerReview(...args),
  },
}));
vi.mock('../src/features/marketplace/components/WorkspaceLayout', () => ({ Empty: () => null, Field: () => null, PageHeading: () => null, Pill: () => null, uid: vi.fn() }));

function render(page: () => any) { seam.cursor = 0; const tree = page(); seam.effects.splice(0).forEach((effect) => effect()); return tree; }
async function settle(page: () => any) { let tree = render(page); for (let i = 0; i < 8; i++) { await Promise.resolve(); tree = render(page); } return tree; }
function flatten(node: any): string { if (Array.isArray(node)) return node.map(flatten).join(' '); if (!node || typeof node !== 'object') return String(node ?? ''); if (typeof node.type === 'function') return flatten(node.type(node.props)); return flatten(node.props?.children); }

beforeEach(() => {
  seam.slots = []; seam.cursor = 0; seam.effects = [];
  seam.listSellerReviews.mockReset().mockResolvedValue({
    items: [
      {
        id: 'review-1',
        product_id: 'prod-77',
        product_name: 'Outside-page product',
        product_slug: 'outside-page-product',
        order_item_id: 'oi-1',
        order_number: 'ORD-001',
        sku_snapshot: 'SKU-77',
        author_name: 'Buyer',
        rating: 5,
        comment: 'Great',
        status: 'visible',
        seller_reply: null,
        seller_replied_at: null,
        created_at: '2026-11-27T07:00:00Z',
      },
    ],
    average_rating: 5,
    total_reviews: 1,
    unreplied_count: 1,
    page: 1,
    page_size: 10,
    total: 1,
    total_pages: 1,
  });
  seam.replySellerReview.mockReset();
});

describe('seller catalog record associations', () => {
  it('loads seller reviews from the API with product names and customer comments', async () => {
    const page = await settle(SellerReviewsWorkspace);
    expect(seam.listSellerReviews).toHaveBeenCalledWith('seller-shop', expect.objectContaining({ page: 1, page_size: 10 }));
    expect(flatten(page)).toContain('Outside-page product');
    expect(flatten(page)).toContain('Great');
  });

  it('shows a retryable error when seller reviews cannot be loaded', async () => {
    seam.listSellerReviews.mockRejectedValue(new Error('reviews unavailable'));
    const page = await settle(SellerReviewsWorkspace);
    expect(flatten(page)).toContain('Không thể tải danh sách đánh giá gian hàng.');
    expect(flatten(page)).toContain('Thử lại');
  });
});
