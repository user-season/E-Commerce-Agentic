import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { AdminCustomerDetailPage, AdminShopDetailPage, AdminProductDetailPage, AdminSellerApplicationDetailPage } from '../src/pages/admin/AdminDetailPages';
const seam = vi.hoisted(() => ({ state: {} as Record<string, any> }));
vi.mock('../src/features/admin/hooks/useAdminDetail', () => ({ useAdminDetail: () => seam.state }));
const render = (node: React.ReactNode) => renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>);
const person = { id: 'user-1', email: 'person@example.com', full_name: 'Customer Name', phone: '0900000000', status: 'active' };
beforeEach(() => { seam.state = { data: null, loading: false, error: '', retry: vi.fn() }; });

describe('admin detail presentation', () => {
  it('shows customer profile, roles, addresses, and counts', () => {
    seam.state.data = { ...person, created_at: null, roles: ['customer'], counts: { orders: 4, shops: 0 },
      addresses: [{ id: 'addr', recipient_name: 'Recipient', recipient_phone: '0900000001', address_line: '123 Test Street', province: 'HCM', district: 'District', ward: 'Ward', is_default: true }] };
    const html = render(<AdminCustomerDetailPage />);
    expect(html).toContain('Customer Name'); expect(html).toContain('person@example.com');
    expect(html).toContain('123 Test Street'); expect(html).toContain('0900000001'); expect(html).toContain('customer'); expect(html).toContain('/admin/customers');
  });
  it('shows shop details and links to the owner account', () => {
    seam.state.data = { id: 'shop-1', name: 'Pending Shop', slug: 'pending-shop', status: 'suspended', description: 'Shop policy',
      created_at: null, owner: person, counts: { products: 5, orders: 2 } };
    const html = render(<AdminShopDetailPage />);
    expect(html).toContain('Shop policy'); expect(html).toContain('/admin/customers/user-1'); expect(html).toContain('Pending Shop');
  });
  it('shows pending product content, images, variants, price and shop link', () => {
    seam.state.data = { id: 'product-1', name: 'Review Product', slug: 'review', status: 'pending', shop_id: 'shop-1', shop_name: 'Shop',
      description: '<script>unsafe()</script>', category_name: 'Clothes', brand_name: 'Brand', created_at: null,
      images: [{ id: 'image-1', url: 'https://example.com/image.jpg' }],
      variants: [{ id: 'variant-1', sku: 'SKU-1', price: '150000.00', is_active: true, attributes: { Size: 'L' } }] };
    const html = render(<AdminProductDetailPage />);
    expect(html).toContain('Review Product'); expect(html).toContain('SKU-1'); expect(html).toContain('Size: L');
    expect(html).toContain('https://example.com/image.jpg'); expect(html).toContain('/admin/sellers/shop-1');
    expect(html).toContain('&lt;script&gt;'); expect(html).not.toContain('<script>');
  });
  it('shows application details before review including applicant and rejection reason', () => {
    seam.state.data = { id: 'application-1', shop_name: 'Business', slug: 'business', business_type: 'company', status: 'rejected',
      applicant: person, rejection_reason: 'Missing information', reviewed_at: null, created_at: null };
    const html = render(<AdminSellerApplicationDetailPage />);
    expect(html).toContain('Doanh nghiệp'); expect(html).toContain('Missing information'); expect(html).toContain('person@example.com');
    expect(html).toContain('/admin/seller-approvals');
  });
  it('handles missing optional profile data and empty product collections', () => {
    seam.state.data = { ...person, phone: null, roles: [], created_at: null, addresses: [], counts: { orders: 0, shops: 0 } };
    const userHtml = render(<AdminCustomerDetailPage />);
    expect(userHtml).toContain('Chưa có thông tin'); expect(userHtml).toContain('Chưa có địa chỉ đã lưu.');
    seam.state.data = { id: 'product', name: 'Draft', slug: 'draft', status: 'pending', shop_id: 'shop', shop_name: 'Shop',
      description: null, category_name: 'Category', brand_name: null, created_at: null, images: [], variants: [] };
    const productHtml = render(<AdminProductDetailPage />);
    expect(productHtml).toContain('Chưa có mô tả.'); expect(productHtml).toContain('Chưa có hình ảnh.');
    expect(productHtml).toContain('Chưa có biến thể sản phẩm.');
  });
  it('renders loading and errors instead of misleading record content', () => {
    seam.state.loading = true;
    expect(render(<AdminProductDetailPage />)).toContain('Đang tải chi tiết');
    seam.state.loading = false; seam.state.error = 'Không thể tải chi tiết';
    const html = render(<AdminProductDetailPage />); expect(html).toContain('role="alert"'); expect(html).toContain('Thử lại');
    expect(html).not.toContain('Biến thể và giá bán');
  });
});
