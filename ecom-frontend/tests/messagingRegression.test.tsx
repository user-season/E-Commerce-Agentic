import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
const seam = vi.hoisted(() => ({ slots: [] as any[], cursor: 0, effects: [] as Array<() => void>,
  customer: vi.fn(), seller: vi.fn(), create: vi.fn(), send: vi.fn(), history: vi.fn(),
  query: '',
  shops: [{ id: 'a', name: 'A' }, { id: 'b', name: 'B' }, { id: 'c', name: 'C' }],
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
vi.mock('react-router', () => ({ Link: 'a', useSearchParams: () => [new URLSearchParams(seam.query)] }));
vi.mock('../src/app/providers/MarketplaceProvider', () => ({ useMarketplace: () => ({ shops: [...seam.shops] }) }));
vi.mock('../src/app/providers/AuthProvider', () => ({ useAuth: () => ({ isAuthenticated: true, user: { id: 'buyer' } }) }));
vi.mock('../src/app/providers/ShopProvider', () => ({ useShop: () => ({}) }));
vi.mock('../src/lib/api', () => ({ ApiError: class extends Error {}, sellerService: {
  getCustomerConversations: (...args: any[]) => seam.customer(...args), getSellerConversations: (...args: any[]) => seam.seller(...args),
  getMyShops: async () => [seam.shops[0]], getOrCreateConversation: (...args: any[]) => seam.create(...args),
  sendConversationMessage: (...args: any[]) => seam.send(...args), getConversationMessages: (...args: any[]) => seam.history(...args),
} }));
import { CustomerMessagesPage } from '../src/pages/customer/CustomerExtrasPages';
import { SellerMessagesPage } from '../src/pages/seller/SellerOperationsPages';
import { InboxThreadList } from '../src/features/marketplace/components/InboxThreadList';
import { truncateMessagePreview } from '../src/features/marketplace/utils/messages';
const thread = (id: string) => ({ id, shop_id: id, shop_name: id, customer_id: 'buyer', customer_name: 'Buyer', customer_email: '',
  messages: [{ id: `message-${id}`, conversation_id: id, sender_id: 'buyer', sender_name: 'Buyer', body: `History ${id}`, created_at: '2026-01-01T00:00:00Z' }] });
function render(page: () => any) { seam.cursor = 0; const tree = page(); seam.effects.splice(0).forEach((effect) => effect()); return tree; }
async function settle(page: () => any) { let tree; for (let i = 0; i < 10; i++) { await Promise.resolve(); tree = render(page); } return tree; }
function find(node: any, predicate: (node: any) => boolean): any {
  if (Array.isArray(node)) { for (const child of node) { const found = find(child, predicate); if (found) return found; } return; }
  if (!node || typeof node !== 'object') return;
  return predicate(node) ? node : find(node.props?.children, predicate);
}
beforeEach(() => { seam.slots = []; seam.effects = []; seam.cursor = 0; seam.query = '';
  seam.customer.mockReset().mockResolvedValue([thread('a')]); seam.seller.mockReset().mockResolvedValue([thread('a')]);
  seam.create.mockReset(); seam.send.mockReset(); seam.history.mockReset().mockResolvedValue([]);
  vi.stubGlobal('window', { setTimeout: vi.fn(), clearTimeout: vi.fn() });
});
afterEach(() => vi.unstubAllGlobals());

describe('messaging async regressions', () => {
  it('shows an empty inbox without creating a conversation despite public shops', async () => {
    seam.customer.mockResolvedValue([]);
    render(CustomerMessagesPage); const tree = await settle(CustomerMessagesPage);
    expect(JSON.stringify(tree)).toContain('Bạn chưa có cuộc trò chuyện nào.');
    expect(find(tree, (node) => node.type === 'select')).toBeUndefined();
    expect(find(tree, (node) => node.type === 'textarea')).toBeUndefined();
    expect(seam.create).not.toHaveBeenCalled();
  });
  it('lists only messaged contacts and switches without creating threads', async () => {
    seam.customer.mockResolvedValue([thread('a'), thread('b'), { ...thread('c'), messages: [] }]);
    render(CustomerMessagesPage); let tree = await settle(CustomerMessagesPage);
    const list = find(tree, (node) => node.type === InboxThreadList);
    expect(list.props.conversations.map((item: any) => item.shop_id)).toEqual(['a', 'b']);
    list.props.onSelect(list.props.conversations[1]);
    tree = render(CustomerMessagesPage);
    expect(find(tree, (node) => node.type === InboxThreadList).props.activeId).toBe('b');
    expect(JSON.stringify(tree)).toContain('History b');
    expect(seam.create).not.toHaveBeenCalled();
    expect(seam.customer).toHaveBeenCalledOnce();
  });
  it('truncates long last message preview cleanly with ellipsis', () => {
    const longText = 'Xin chào shop, cho mình hỏi sản phẩm áo khoác gió chống nước size L màu đen hiện còn hàng không ạ?';
    const preview = truncateMessagePreview(longText, 40);
    expect(preview.length).toBeLessThanOrEqual(41);
    expect(preview.endsWith('…')).toBe(true);
    expect(truncateMessagePreview('Tin nhắn ngắn', 40)).toBe('Tin nhắn ngắn');
  });
  it('opens a new thread only for an explicit shop link', async () => {
    seam.query = 'shopId=c';
    seam.customer.mockResolvedValue([]);
    seam.create.mockResolvedValue({ ...thread('c'), messages: [] });
    render(CustomerMessagesPage); const tree = await settle(CustomerMessagesPage);
    expect(seam.create).toHaveBeenCalledExactlyOnceWith('c');
    expect(find(tree, (node) => node.type === InboxThreadList).props.activeId).toBe('c');
    expect(find(tree, (node) => node.type === 'textarea')).toBeDefined();
  });
  it('ignores an older explicit shop request after navigation', async () => {
    let resolveB!: (value: any) => void;
    seam.query = 'shopId=b';
    seam.create.mockImplementation((id: string) => id === 'b'
      ? new Promise((resolve) => { resolveB = resolve; }) : Promise.resolve(thread('c')));
    render(CustomerMessagesPage); await settle(CustomerMessagesPage);
    seam.query = 'shopId=c';
    render(CustomerMessagesPage); await settle(CustomerMessagesPage);
    resolveB(thread('b'));
    const tree = await settle(CustomerMessagesPage);
    expect(find(tree, (node) => node.type === InboxThreadList).props.activeId).toBe('c');
  });
  it.each([['customer', CustomerMessagesPage, 'textarea'], ['seller', SellerMessagesPage, 'input']] as const)(
    '%s clears a committed draft and displays the POST response without another GET', async (_name, page, inputType) => {
      render(page); let tree = await settle(page);
      find(tree, (node) => node.type === inputType).props.onChange({ target: { value: 'Hello' } });
      tree = render(page);
      seam.send.mockResolvedValue({ id: 'sent', conversation_id: 'a', sender_id: 'buyer', sender_name: 'Buyer', body: 'Hello', created_at: '2026-01-01T00:00:00Z' });
      const calls = seam.customer.mock.calls.length + seam.seller.mock.calls.length;
      find(tree, (node) => node.type === 'button' && node.props.className === 'btn btn-dark').props.onClick();
      tree = await settle(page);
      expect(find(tree, (node) => node.type === inputType).props.value).toBe('');
      expect(JSON.stringify(tree)).toContain('Hello');
      expect(seam.customer.mock.calls.length + seam.seller.mock.calls.length).toBe(calls);
      expect(seam.send).toHaveBeenCalledOnce();
    });
  it('schedules the next seller poll only after the previous request finishes', async () => {
    let resolve!: (value: any) => void;
    seam.seller.mockReturnValue(new Promise((done) => { resolve = done; }));
    render(SellerMessagesPage); await settle(SellerMessagesPage);
    expect(seam.seller).toHaveBeenCalledOnce(); expect(window.setTimeout).not.toHaveBeenCalled();
    resolve([thread('a')]); await settle(SellerMessagesPage);
    expect(window.setTimeout).toHaveBeenCalledOnce();
  });
});
