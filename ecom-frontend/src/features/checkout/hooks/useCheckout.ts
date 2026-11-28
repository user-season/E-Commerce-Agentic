import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router';
import { shippingMethods } from '../../../data/checkout';
import { usersService, ordersService, ApiError, type AddressRead } from '../../../lib/api';
import type { CheckoutQuote, CheckoutRequest } from '../../../lib/api/services/ordersService';
import { useShop } from '../../../app/providers/ShopProvider';
import { useAuth } from '../../../app/providers/AuthProvider';
import { getCheckoutTotals } from '../utils/checkoutTotals';
import { moneyDecimal } from '../../../lib/money';
import { toast } from '../../../lib/toast';
import { submitCheckout } from '../utils/submitCheckout';
import { readPendingCheckout, storePendingCheckout } from '../utils/pendingCheckout';

export function useCheckout() {
  const shop = useShop();
  const auth = useAuth();
  const account = auth.user?.id ?? '';
  const navigate = useNavigate();
  const [addresses, setAddresses] = useState<AddressRead[]>([]);
  const [addressesLoading, setAddressesLoading] = useState(true);
  const lines = shop.selectedCheckoutLines();
  const [addressId, setAddressId] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const lock = useRef(false);
  const [pending, setPending] = useState<{ account: string; payload: CheckoutRequest | null }>(() => ({ account, payload: readPendingCheckout(account) }));
  const retryPayload = pending.account === account ? pending.payload : readPendingCheckout(account);
  const pendingRef = useRef(retryPayload);
  pendingRef.current = retryPayload;
  const [quoteState, setQuoteState] = useState<{ key: string; quote: CheckoutQuote | null; error: string }>({ key: '', quote: null, error: '' });
  const [revision, setRevision] = useState(0);
  const [quoteLoading, setQuoteLoading] = useState(false);
  const lineSignature = JSON.stringify(lines.map((line) => [line.cartItemId ?? line.key, line.quantity, moneyDecimal(line.lineTotal)]));
  const ready = !shop.cartLoading && !shop.cartError && shop.isServerCart && !addressesLoading && !!addressId && lines.length > 0;
  const quoteKey = JSON.stringify([account, addressId, lineSignature, revision]);
  const quote = ready && quoteState.key === quoteKey ? quoteState.quote : null;
  const currentQuoteKey = useRef(quoteKey);
  currentQuoteKey.current = quoteKey;

  useEffect(() => {
    let active = true;
    setAddressesLoading(true); setAddresses([]); setAddressId('');
    usersService.listAddresses().then((items) => {
      if (!active) return;
      setAddresses(items);
      setAddressId(items.find((item) => item.is_default)?.id || items[0]?.id || '');
    }).catch((cause: unknown) => {
      if (active) {
        const message = cause instanceof ApiError ? cause.message : 'Không thể tải địa chỉ giao hàng.';
        setError(message);
        toast.error(message, { id: 'checkout-address-error' });
      }
    }).finally(() => { if (active) setAddressesLoading(false); });
    return () => { active = false; };
  }, [account]);

  useEffect(() => {
    if (!ready || retryPayload) return;
    let active = true;
    setQuoteLoading(true);
    const request = { address_id: addressId, payment_method: 'COD' as const,
      cart_item_ids: lines.map((line) => line.cartItemId ?? line.key) };
    ordersService.quoteCheckout(request).then((value) => {
      if (active) setQuoteState({ key: quoteKey, quote: value, error: '' });
    }).catch((cause: unknown) => {
      if (active) {
        const message = cause instanceof ApiError ? cause.message : 'Không thể tải tổng COD. Vui lòng thử lại.';
        setQuoteState({ key: quoteKey, quote: null, error: message });
        toast.error(message, { id: 'checkout-quote-error' });
      }
    }).finally(() => { if (active) setQuoteLoading(false); });
    return () => { active = false; };
  }, [quoteKey, ready, !!retryPayload]);

  const localTotals = useMemo(() => getCheckoutTotals(lines, { ...shippingMethods[0], fee: 0, freeFrom: 0 }, '', []), [lineSignature]);
  const totals = quote ? { ...localTotals, subtotal: quote.subtotal_amount,
    lines: lines.map((line) => {
      const priced = quote.lines.find((item) => item.cart_item_id === (line.cartItemId ?? line.key));
      return priced ? { ...line, unitPrice: priced.unit_price, lineTotal: priced.total_amount, quantity: priced.quantity } : line;
    }), shippingFee: quote.shipping_amount, total: quote.total_amount } : localTotals;
  const savePending = (payload: CheckoutRequest | null) => {
    pendingRef.current = payload; storePendingCheckout(account, payload); setPending({ account, payload });
  };

  const placeOrder = async () => {
    if (lock.current) return;
    setError('');
    // An uncertain POST is retried byte-for-byte even before React rerenders.
    const retry = pendingRef.current;
    if (!retry) {
      if (!ready || !quote || quoteLoading || currentQuoteKey.current !== quoteKey) {
        const message = 'Vui lòng chờ báo giá cuối và kiểm tra giỏ hàng.';
        setError(message);
        toast.warning(message);
        return;
      }
      if (!addresses.some((item) => item.id === addressId)) {
        const message = 'Vui lòng chọn địa chỉ nhận hàng.';
        setError(message);
        toast.warning(message);
        return;
      }
      if (lines.some((line) => line.quantity > line.variant.stock)) {
        const message = 'Một SKU không đủ tồn khả dụng. Vui lòng điều chỉnh số lượng trong giỏ.';
        setError(message);
        toast.warning(message);
        return;
      }
    }
    const payload: CheckoutRequest = retry ?? {
      address_id: addressId, payment_method: 'COD', cart_item_ids: lines.map((line) => line.cartItemId ?? line.key),
      expected_total: moneyDecimal(quote!.total_amount), quote_token: quote!.quote_token,
      idempotency_key: crypto.randomUUID(),
    };
    lock.current = true; setSubmitting(true); savePending(payload);
    try {
      await submitCheckout(payload, {
        checkout: ordersService.checkout, refreshCart: shop.refreshCart,
        clearSelection: () => { savePending(null); shop.clearSelectedCheckout(); },
        openOrder: (id) => navigate(`/orders/${id}/success`, { replace: true }), warn: shop.notify,
      });
      toast.success('Đặt hàng thành công!');
    } catch (cause) {
      if (cause instanceof ApiError && cause.status >= 400 && cause.status < 500 && cause.status !== 408 && cause.status !== 429) {
        savePending(null);
        // An old closure must not re-enable submission with the rejected quote.
        currentQuoteKey.current = '';
        setQuoteState({ key: '', quote: null, error: '' });
        if (cause.status === 409) {
          const message = cause.message.includes('prices changed')
            ? 'Giá hoặc thông tin đơn đã thay đổi. Hãy kiểm tra báo giá mới và bấm đặt hàng lần nữa để xác nhận.'
            : `${cause.message} Vui lòng kiểm tra giỏ trước khi đặt lại.`;
          setError(message);
          toast.warning(message);
          try { await shop.refreshCart(); } catch { /* Provider exposes its retry error. */ }
        } else {
          setError(cause.message);
          toast.error(cause.message);
        }
        setRevision((value) => value + 1);
      } else {
        const message = 'Chưa xác nhận được kết quả đặt hàng. Bấm “Kiểm tra lại đơn vừa gửi” để thử lại an toàn, không tạo đơn mới.';
        setError(message);
        toast.error(message);
      }
    } finally { lock.current = false; setSubmitting(false); }
  };

  return { totals, addresses, addressesLoading, addressId, setAddressId,
    cartLoading: shop.cartLoading, cartError: shop.cartError, refreshCart: shop.refreshCart,
    quote, quoteLoading: ready && !quote && !quoteState.error || quoteLoading,
    quoteError: quoteState.key === quoteKey ? quoteState.error : '',
    refreshQuote: () => setRevision((value) => value + 1),
    canSubmit: !!retryPayload || (!!quote && !quoteLoading && ready && currentQuoteKey.current === quoteKey),
    recovering: !!retryPayload, error, submitting, placeOrder };
}
