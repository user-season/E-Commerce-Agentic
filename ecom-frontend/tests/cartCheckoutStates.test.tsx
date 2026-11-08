import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
const seam = vi.hoisted(() => ({ cart: {} as Record<string, any>, checkout: {} as Record<string, any> }));
vi.mock('../src/features/cart/hooks/useCart', () => ({ useCart: () => seam.cart }));
vi.mock('../src/features/checkout/hooks/useCheckout', () => ({ useCheckout: () => seam.checkout }));
import CartPage from '../src/pages/CartPage';
import CheckoutPage from '../src/pages/CheckoutPage';
const render = (element: React.ReactNode) => renderToStaticMarkup(<MemoryRouter>{element}</MemoryRouter>);

describe('loading, error and empty are distinct visible states', () => {
  it('cart does not show empty while the server request is pending', () => {
    seam.cart = { cartLines: [], cartLoading: true, cartError: null };
    const markup = render(<CartPage />); expect(markup).toContain('Đang tải giỏ hàng'); expect(markup).not.toContain('<h2>Giỏ hàng trống');
  });
  it('cart exposes retry instead of an empty-cart message after GET500', () => {
    seam.cart = { cartLines: [], cartLoading: false, cartError: 'Server unavailable' };
    const markup = render(<CartPage />); expect(markup).toContain('Server unavailable'); expect(markup).toContain('Tải lại giỏ'); expect(markup).not.toContain('<h2>Giỏ hàng trống');
  });
  it('cart shows empty only after successful loading', () => {
    seam.cart = { cartLines: [], cartLoading: false, cartError: null };
    expect(render(<CartPage />)).toContain('<h2>Giỏ hàng trống');
  });
  it('checkout waits for hydration before declaring no selected products', () => {
    seam.checkout = { totals: { quantity: 0 }, cartLoading: true, cartError: null };
    const markup = render(<CheckoutPage />); expect(markup).toContain('Đang tải giỏ hàng'); expect(markup).not.toContain('Không có sản phẩm để thanh toán');
  });
  it('checkout displays cart errors with retry, not an empty or active submit state', () => {
    seam.checkout = { totals: { quantity: 0 }, cartLoading: false, cartError: 'Cart failed' };
    const markup = render(<CheckoutPage />); expect(markup).toContain('Cart failed'); expect(markup).toContain('Tải lại giỏ'); expect(markup).not.toContain('Đặt hàng COD');
  });
});
