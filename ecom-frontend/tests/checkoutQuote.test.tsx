import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { quoteCheckout } from '../src/lib/api/services/ordersService';
import { CheckoutSummary } from '../src/features/checkout/components/CheckoutSummary';
import { readPendingCheckout, storePendingCheckout } from '../src/features/checkout/utils/pendingCheckout';

afterEach(() => vi.unstubAllGlobals());
describe('checkout quote contract', () => {
  it('normalizes Decimal server quote totals and per-line money', async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ quote_token: 'a'.repeat(64),
      subtotal_amount: '75.30', shipping_amount: '0.00', total_amount: '75.30', shipping_policy: 'FREE_SHIPPING',
      shops: [{ shop_id: 'shop', subtotal_amount: '75.30', shipping_amount: '0.00', total_amount: '75.30' }],
      lines: [{ cart_item_id: 'line', quantity: 3, unit_price: '25.10', total_amount: '75.30' }],
    }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    vi.stubGlobal('fetch', fetch);
    const quote = await quoteCheckout({ address_id: 'address', payment_method: 'COD', cart_item_ids: ['line'] });
    expect(quote.total_amount).toBe(75.3); expect(quote.lines[0].unit_price).toBe(25.1);
    expect(quote.shops[0].shipping_amount).toBe(0); expect(fetch.mock.calls[0][0]).toContain('/checkout/quote');
  });
  it('shows final COD total and explicit free shipping with disabled unquoted submit', () => {
    const totals = { subtotal: 75, quantity: 2, total: 75 } as never;
    const markup = renderToStaticMarkup(<CheckoutSummary totals={totals} error="" submitting={false} onSubmit={vi.fn()} />);
    expect(markup).toContain('Tổng cần trả khi nhận'); expect(markup).toContain('Miễn phí cho mọi shop');
    expect(markup).not.toContain('Chưa bao gồm'); expect(markup).toContain('disabled');
  });
  it('storage unavailable or invalid pending data does not crash checkout', () => {
    vi.stubGlobal('sessionStorage', { getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); }, removeItem() { throw new Error('blocked'); } });
    expect(readPendingCheckout('buyer')).toBeNull(); expect(() => storePendingCheckout('buyer', null)).not.toThrow();
  });
});
