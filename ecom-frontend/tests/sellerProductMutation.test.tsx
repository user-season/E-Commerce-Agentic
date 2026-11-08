import { beforeEach, describe, expect, it, vi } from 'vitest';
const seam = vi.hoisted(() => ({ slots: [] as any[], cursor: 0, effects: [] as Array<() => void>, getProduct: vi.fn(), save: vi.fn(), stock: vi.fn(),
  saved: { id: 'product', shop_id: 'shop', name: 'Original', slug: 'original', category_id: 'category', brand_id: null, description: '', status: 'draft', images: [], variants: [] as any[], rejection_reason: null },
}));
vi.mock('react', async (original) => ({ ...await original<typeof import('react')>(),
  useState(initial: any) { const i = seam.cursor++; if (!(i in seam.slots)) seam.slots[i] = typeof initial === 'function' ? initial() : initial;
    return [seam.slots[i], (next: any) => { seam.slots[i] = typeof next === 'function' ? next(seam.slots[i]) : next; }]; },
  useRef(initial: any) { const i = seam.cursor++; if (!(i in seam.slots)) seam.slots[i] = { current: initial }; return seam.slots[i]; },
  useEffect(effect: () => any, deps: any[]) { const i = seam.cursor++; const previous = seam.slots[i];
    if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) {
      previous?.cleanup?.(); const state = { deps, cleanup: undefined as any }; seam.slots[i] = state;
      seam.effects.push(() => { state.cleanup = effect(); });
    }
  },
}));
vi.mock('react-router', () => ({ useParams: () => ({ id: 'product' }), useNavigate: () => vi.fn(), Link: 'a' }));
vi.mock('../src/lib/api', () => ({ sellerService: { getMyShops: async () => [{ id: 'shop', name: 'Shop', status: 'active' }] } }));
vi.mock('../src/lib/api/services/catalogService', () => ({ listCategories: async () => [], listBrands: async () => [] }));
vi.mock('../src/lib/api/services/sellerProductsService', async (original) => ({ ...await original<typeof import('../src/lib/api/services/sellerProductsService')>(),
  getSellerProduct: (...args: any[]) => seam.getProduct(...args), saveSellerMetadata: (...args: any[]) => seam.save(...args), adjustSellerStock: (...args: any[]) => seam.stock(...args),
}));
import { SellerProductFormPage } from '../src/pages/seller/SellerProductsPages';
import { SavedButRefreshFailed } from '../src/lib/api/services/sellerProductsService';
function render() { seam.cursor = 0; const tree = SellerProductFormPage(); seam.effects.splice(0).forEach((effect) => effect()); return tree; }
async function settle() { let tree = render(); for (let i = 0; i < 8; i++) { await Promise.resolve(); tree = render(); } return tree; }
function find(node: any, predicate: (node: any) => boolean): any {
  if (Array.isArray(node)) { for (const child of node) { const found = find(child, predicate); if (found) return found; } return; }
  if (!node || typeof node !== 'object') return;
  if (predicate(node)) return node;
  return find(node.props?.children, predicate);
}
beforeEach(() => { seam.slots = []; seam.cursor = 0; seam.effects = []; seam.getProduct.mockReset().mockResolvedValue(seam.saved); seam.save.mockReset(); seam.stock.mockReset(); });

describe('seller product mutation result reuse', () => {
  it('uses refreshed detail returned by metadata service without an extra GET', async () => {
    const tree = await settle(); seam.getProduct.mockClear(); seam.save.mockResolvedValue({ ...seam.saved, status: 'pending' });
    await find(tree, (node) => node.type === 'form').props.onSubmit({ preventDefault() {} });
    expect(seam.save).toHaveBeenCalledOnce(); expect(seam.getProduct).not.toHaveBeenCalled();
    expect(JSON.stringify(await settle())).toContain('Chờ duyệt');
  });
  it('marks committed-but-refresh-failed state stale without repeating a GET or write', async () => {
    const tree = await settle(); seam.getProduct.mockClear(); seam.save.mockRejectedValue(new SavedButRefreshFailed('product'));
    await find(tree, (node) => node.type === 'form').props.onSubmit({ preventDefault() {} });
    expect(seam.save).toHaveBeenCalledOnce(); expect(seam.getProduct).not.toHaveBeenCalled();
    const next = render(); expect(JSON.stringify(next)).toContain('Tải lại dữ liệu máy chủ');
    expect(find(next, (node) => node.type === 'fieldset').props.disabled).toBe(true);
  });
});
