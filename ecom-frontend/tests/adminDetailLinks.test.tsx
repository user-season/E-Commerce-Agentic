import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
const seam = vi.hoisted(() => ({ values: [] as unknown[] }));
vi.mock('react', async (original) => ({ ...await original<typeof import('react')>(),
  useState: () => [seam.values.shift(), vi.fn()], useEffect: () => {},
}));
vi.mock('../src/app/providers/ShopProvider', () => ({ useShop: () => ({ notify: vi.fn() }) }));
import { AdminCustomersPage, AdminSellersPage, AdminSellerApprovalsPage } from '../src/pages/admin/AdminPeoplePages';
import { AdminModerationPage } from '../src/pages/admin/AdminCatalogPages';
beforeEach(() => { seam.values = []; });
describe('admin list detail navigation', () => {
  it.each([
    [AdminCustomersPage, { id: 'user-1', full_name: 'Customer', email: 'customer@example.com', status: 'active' }, '/admin/customers/user-1'],
    [AdminSellersPage, { id: 'shop-1', name: 'Shop', slug: 'shop', owner_id: 'user-1', status: 'active' }, '/admin/sellers/shop-1'],
    [AdminSellerApprovalsPage, { id: 'application-1', shop_name: 'Application', slug: 'application', business_type: 'individual', status: 'pending' }, '/admin/seller-approvals/application-1'],
    [AdminModerationPage, { id: 'product-1', shop_id: 'shop-1', name: 'Product', slug: 'product', status: 'pending' }, '/admin/moderation/product-1'],
  ])('links each list record to its admin detail view', (Page, record, destination) => {
    seam.values = [[record], false, ''];
    const html = renderToStaticMarkup(<MemoryRouter><Page /></MemoryRouter>);
    expect(html).toContain(`href="${destination}"`); expect(html).toContain('Xem chi tiết');
  });
});
