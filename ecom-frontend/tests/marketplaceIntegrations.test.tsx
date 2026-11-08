import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { normalizeMoney, sumMoney, moneyDecimal } from '../src/lib/money';
import { getCheckoutTotals } from '../src/features/checkout/utils/checkoutTotals';
import { submitCheckout } from '../src/features/checkout/utils/submitCheckout';
import { shippingMethods } from '../src/data/checkout';
import { mapCartLine } from '../src/features/cart/utils/mapCartLine';
import { getCart } from '../src/lib/api/services/cartService';
import { ApiError } from '../src/lib/api/errors';
import * as seller from '../src/lib/api/services/sellerProductsService';
import { deliveredReviewCandidates, loadCustomerReviews, reviewSummary } from '../src/features/reviews/reviewData';
import { ProductReviewInformation } from '../src/features/reviews/ProductReviewInformation';
import type { OrderDetail } from '../src/lib/api/services/ordersService';
import type { ReviewRead } from '../src/lib/api/services/reviewsService';

const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const product: seller.SellerProductDetail = {
  id: 'product-id', shop_id: 'shop-id', category_id: 'category-id', brand_id: null,
  name: 'Real Product', slug: 'real-product', description: null, status: 'draft',
  images: [], variants: [], rejection_reason: null,
};
const review: ReviewRead = { id: 'review', order_item_id: 'already-reviewed', product_id: 'product-id', rating: 4, comment: 'Saved review' };
const detail = { order: { id: 'order', order_number: 'NAOH-REAL', status: 'IN_PROGRESS', total_amount: 50 }, shipping_address: {}, shop_orders: [
  { order: { id: 'delivered', order_id: 'order', shop_id: 'shop-id', status: 'DELIVERED', subtotal_amount: 25 }, shop_name: 'Actual shop', items: [
    { id: 'eligible-item', product_id: 'product-id', product_name: 'Real Product', sku_snapshot: 'SKU', attributes_snapshot: {}, quantity: 1, unit_price: 25, total_amount: 25 },
    { id: 'already-reviewed', product_id: 'product-id', product_name: 'Real Product', sku_snapshot: 'SKU2', attributes_snapshot: {}, quantity: 1, unit_price: 25, total_amount: 25 },
  ] },
  { order: { id: 'pending', order_id: 'order', shop_id: 'shop-two', status: 'PENDING', subtotal_amount: 25 }, shop_name: 'Other shop', items: [
    { id: 'not-delivered', product_id: 'other', product_name: 'Pending Product', sku_snapshot: 'SKU3', attributes_snapshot: {}, quantity: 1, unit_price: 25, total_amount: 25 },
  ] },
] } satisfies OrderDetail;
afterEach(() => vi.unstubAllGlobals());

describe('real API money contracts', () => {
  it('normalizes multiple Decimal cart lines before checkout totals', async () => {
    const items = ['25.00', '50.00', '0.00'].map((amount, index) => ({ id: `line-${index}`, variant_id: `sku-${index}`, quantity: 1, unit_price: amount, subtotal: amount,
      product_id: `product-${index}`, product_slug: 'product', product_name: 'Product', shop_id: `shop-${index}`, shop_name: 'Shop', sku: 'SKU', attributes: {}, available_quantity: 1, image_url: null }));
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({ items, total: '75.00' })));
    const cart = await getCart();
    const totals = getCheckoutTotals(cart.items.map(mapCartLine), shippingMethods[0], '', []);
    expect(totals.subtotal).toBe(75); expect(totals.quantity).toBe(3);
    expect(moneyDecimal(totals.subtotal)).toBe('75.00');
  });
  it('sums fractional and large money exactly within safe limits', () => {
    expect(sumMoney(['0.10', '0.20', 0])).toBe(0.3);
    expect(normalizeMoney('1000000000.99')).toBe(1000000000.99);
    expect(() => normalizeMoney('9007199254740991.00')).toThrow();
    expect(() => normalizeMoney('NaN')).toThrow();
    expect(() => normalizeMoney('25.001')).toThrow();
  });
});

describe('committed checkout and recovery', () => {
  it('POST201 and cart500 still opens the committed order, never repeats checkout', async () => {
    const checkout = vi.fn().mockResolvedValue({ id: 'durable-order', total_amount: 75 });
    const openOrder = vi.fn(); const warn = vi.fn(); const clearSelection = vi.fn();
    const result = await submitCheckout({ address_id: 'address', payment_method: 'COD', cart_item_ids: ['line'], expected_total: '75.00', quote_token: 'a'.repeat(64), idempotency_key: 'retry-key' }, {
      checkout, openOrder, warn, clearSelection, refreshCart: vi.fn().mockRejectedValue(new Error('500')),
    });
    expect(result.id).toBe('durable-order'); expect(checkout).toHaveBeenCalledTimes(1);
    expect(openOrder).toHaveBeenCalledWith('durable-order'); expect(clearSelection).toHaveBeenCalledOnce(); expect(warn).toHaveBeenCalledOnce();
  });
  it('POST409 does not clear selection or report success', async () => {
    const openOrder = vi.fn(); const clearSelection = vi.fn();
    await expect(submitCheckout({ address_id: 'address', payment_method: 'COD', cart_item_ids: ['line'], expected_total: '25.00', quote_token: 'a'.repeat(64), idempotency_key: 'retry-key' }, {
      checkout: vi.fn().mockRejectedValue(new ApiError(409, 'prices changed')), openOrder, clearSelection, warn: vi.fn(), refreshCart: vi.fn(),
    })).rejects.toThrow();
    expect(openOrder).not.toHaveBeenCalled(); expect(clearSelection).not.toHaveBeenCalled();
  });
});

describe('seller durable API writes', () => {
  it('creates UUID draft, only sends actual ProductCreate fields', async () => {
    const fetch = vi.fn().mockResolvedValue(response(product, 201)); vi.stubGlobal('fetch', fetch);
    expect((await seller.createSellerDraft({ shop_id: product.shop_id, category_id: product.category_id, brand_id: null, name: ' Real Product ', slug: product.slug, description: null })).id).toBe(product.id);
    const [url, init] = fetch.mock.calls[0]; expect(String(url)).toContain('/seller/products');
    expect(init.method).toBe('POST'); expect(JSON.parse(init.body)).toMatchObject({ name: 'Real Product', slug: 'real-product', shop_id: 'shop-id' });
  });
  it('recovers lost draft response by unique slug without automatically replaying POST', async () => {
    const fetch = vi.fn().mockRejectedValueOnce(new TypeError('network')).mockResolvedValueOnce(response([product])); vi.stubGlobal('fetch', fetch);
    expect((await seller.createSellerDraft(product)).id).toBe(product.id); expect(fetch).toHaveBeenCalledTimes(2);
    expect(fetch.mock.calls[0][1].method).toBe('POST'); expect(fetch.mock.calls[1][1].method).toBe('GET');
  });
  it('patches name and description only, never category or brand', async () => {
    const fetch = vi.fn().mockResolvedValueOnce(response(product)).mockResolvedValueOnce(response(product)); vi.stubGlobal('fetch', fetch);
    await seller.saveSellerMetadata(product, ' Updated name ', 'Changed description');
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ name: 'Updated name', description: 'Changed description' });
  });
  it('preserves saved state when child POST succeeds and detail refresh fails', async () => {
    const fetch = vi.fn().mockResolvedValueOnce(response({ id: 'sku' }, 201)).mockRejectedValueOnce(new Error('500')); vi.stubGlobal('fetch', fetch);
    await expect(seller.addSellerVariant(product, seller.parseVariantInput('SKU', '25.00', '2', '{"size":"M"}'))).rejects.toBeInstanceOf(seller.SavedButRefreshFailed);
    expect(fetch).toHaveBeenCalledTimes(2); expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ sku: 'SKU', price: '25.00', stock: 2, attributes: { size: 'M' } });
  });
  it('validates SKU attributes, money, integer stock, image URL and locked status before writes', async () => {
    const fetch = vi.fn(); vi.stubGlobal('fetch', fetch);
    expect(() => seller.parseVariantInput('SKU', '-1', '2', '{}')).toThrow();
    expect(() => seller.parseVariantInput('SKU', '25.001', '2', '{}')).toThrow();
    expect(() => seller.parseVariantInput('SKU', '25', '1.5', '{}')).toThrow();
    expect(() => seller.parseVariantInput('SKU', '25', '1', '{"size":2}')).toThrow();
    await expect(seller.addSellerImage(product, 'javascript:alert(1)')).rejects.toThrow();
    await expect(seller.saveSellerMetadata({ ...product, status: 'approved' }, 'Name', '')).rejects.toThrow();
    expect(fetch).not.toHaveBeenCalled();
  });
  it('persists image with server product ID and submits only after a SKU exists', async () => {
    const fetch = vi.fn().mockImplementation(() => Promise.resolve(response(product))); vi.stubGlobal('fetch', fetch);
    await seller.addSellerImage(product, 'https://example.com/image.jpg');
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ url: 'https://example.com/image.jpg', sort_order: 0, variant_id: null });
    await expect(seller.submitSellerProduct(product)).rejects.toThrow();
    expect(fetch).toHaveBeenCalledTimes(2);
  });
  it('adjusts inventory with an explicit reason and never retries an uncertain response', async () => {
    const fetch = vi.fn().mockRejectedValue(new TypeError('lost response')); vi.stubGlobal('fetch', fetch);
    await expect(seller.adjustSellerStock('sku-id', -2, ' Damaged stock ')).rejects.toThrow();
    expect(fetch).toHaveBeenCalledTimes(1); expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ delta: -2, reason: 'Damaged stock' });
    await expect(seller.adjustSellerStock('sku-id', 0, 'x')).rejects.toThrow(); expect(fetch).toHaveBeenCalledTimes(1);
  });
});

describe('real order item reviews', () => {
  it('uses delivered shop-order items even in a partially fulfilled order and excludes reviewed items', () => {
    const candidates = deliveredReviewCandidates([detail], [review]);
    expect(candidates).toEqual([{ id: 'eligible-item', productId: 'product-id', productName: 'Real Product', sku: 'SKU', orderNumber: 'NAOH-REAL', shopName: 'Actual shop' }]);
  });
  it('loads own reviews and actual order detail, not demo orders or product IDs', async () => {
    vi.stubGlobal('fetch', vi.fn((url: string) => Promise.resolve(response(url.endsWith('/reviews/me') ? [review] : url.endsWith('/orders/order') ? detail : [detail.order]))));
    const data = await loadCustomerReviews(); expect(data.warning).toBeNull(); expect(data.candidates[0].id).toBe('eligible-item');
  });
  it('aggregates actual public reviews', () => {
    expect(reviewSummary([review, { ...review, id: 'second', rating: 5 }])).toEqual({ count: 2, rating: 4.5 });
    expect(reviewSummary([])).toEqual({ count: 0, rating: 0 });
  });
  it('renders actual product metadata instead of fabricated demo specifications', () => {
    const item = { id: 'product-id', name: 'Real Product', sellerId: 'shop-id', description: 'Server description', variants: [] } as never;
    const markup = renderToStaticMarkup(<MemoryRouter><ProductReviewInformation product={item} shopName="Actual shop" reviewState={{ reviews: [], loading: false, error: null, rating: 0, count: 0, refetch: vi.fn() }} /></MemoryRouter>);
    expect(markup).toContain('Server description'); expect(markup).toContain('Actual shop'); expect(markup).not.toContain('demo');
  });
});
