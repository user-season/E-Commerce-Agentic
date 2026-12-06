import { beforeEach, describe, expect, it, vi } from 'vitest';
import { WishlistPage } from '../src/pages/customer/CustomerExtrasPages';

const seam = vi.hoisted(() => ({ slots: [] as any[], cursor: 0, effects: [] as Array<() => void>, products: [] as any[], ensureProducts: vi.fn(), wishlist: [] as Array<string | number> }));
vi.mock('react', async (original) => ({ ...await original<typeof import('react')>(),
  useState(initial: any) { const i = seam.cursor++; if (!(i in seam.slots)) seam.slots[i] = typeof initial === 'function' ? initial() : initial; return [seam.slots[i], (next: any) => { seam.slots[i] = typeof next === 'function' ? next(seam.slots[i]) : next; }]; },
  useEffect(effect: () => any, deps: any[]) { const i = seam.cursor++; const previous = seam.slots[i]; if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) { previous?.cleanup?.(); const state = { deps, cleanup: undefined as any }; seam.slots[i] = state; seam.effects.push(() => { state.cleanup = effect(); }); } },
}));
vi.mock('../src/app/providers/MarketplaceProvider', () => ({ useMarketplace: () => ({ publicProducts: seam.products, ensureProducts: seam.ensureProducts }) }));
vi.mock('../src/app/providers/ShopProvider', () => ({ useShop: () => ({ wishlist: seam.wishlist }) }));
vi.mock('../src/components/product/ProductCard', () => ({ ProductCard: ({ product }: { product: { id: string; name: string } }) => ({ type: 'div', props: { children: product.name } }) }));
vi.mock('../src/features/marketplace/components/WorkspaceLayout', () => ({ PageHeading: (props: any) => props.title, Empty: (props: any) => ({ type: 'div', props: { children: props.title } }) }));

function render() { seam.cursor = 0; const tree = WishlistPage(); seam.effects.splice(0).forEach((effect) => effect()); return tree; }
async function settle() { let tree = render(); for (let i = 0; i < 8; i++) { await Promise.resolve(); tree = render(); } return tree; }
function flatten(node: any): string { if (Array.isArray(node)) return node.map(flatten).join(' '); if (!node || typeof node !== 'object') return String(node ?? ''); if (typeof node.type === 'function') return flatten(node.type(node.props)); return flatten(node.props?.children); }

const fullProduct = { id: 'outside-initial-page', name: 'Saved item', slug: 'saved-item', category: 'Tools', brand: 'Shop', image: '', gallery: [], price: 100, rating: 0, reviews: 0, createdAt: '', sellerId: 'shop', description: '', highlights: [], specifications: [], variants: [], summaryOnly: false };

beforeEach(() => {
  seam.slots = []; seam.cursor = 0; seam.effects = [];
  seam.products = [];
  seam.wishlist = ['outside-initial-page'];
  seam.ensureProducts.mockReset().mockResolvedValue([fullProduct]);
});

describe('wishlist on-demand catalog loading', () => {
  it('requests saved products missing from the bounded startup catalog', async () => {
    render();
    expect(seam.ensureProducts).toHaveBeenCalledWith(['outside-initial-page']);
    expect(flatten(await settle())).toContain('Saved item');
  });

  it('does not request products already present with full details', () => {
    seam.products = [fullProduct];
    render();
    expect(seam.ensureProducts).not.toHaveBeenCalled();
  });

  it('shows retry after a product detail request fails', async () => {
    seam.ensureProducts.mockRejectedValue(new Error('catalog unavailable'));
    render();
    expect(flatten(await settle())).toContain('Không thể tải sản phẩm yêu thích');
  });

  it('keeps the empty state when there are no saved IDs', () => {
    seam.wishlist = [];
    const tree = render();
    expect(flatten(tree)).toContain('Bạn chưa có sản phẩm yêu thích nào');
    expect(seam.ensureProducts).not.toHaveBeenCalled();
  });
});
