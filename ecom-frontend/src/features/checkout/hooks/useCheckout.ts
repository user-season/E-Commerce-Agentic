import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router';
import { shippingMethods } from '../../../data/checkout';
import { usersService, ordersService, ApiError, type AddressRead } from '../../../lib/api';
import { useShop } from '../../../app/providers/ShopProvider';
import { getCheckoutTotals } from '../utils/checkoutTotals';

export function useCheckout() {
  const shop = useShop();
  const navigate = useNavigate();
  const [addresses, setAddresses] = useState<AddressRead[]>([]);
  const [addressesLoading, setAddressesLoading] = useState(true);
  const [lines] = useState(shop.selectedCheckoutLines);
  const [addressId, setAddressId] = useState('');
  const [shippingId, setShippingId] = useState(shippingMethods[0].id);
  const [paymentId, setPaymentId] = useState<string>('cod');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    usersService.listAddresses()
      .then((items) => {
        if (!active) return;
        setAddresses(items);
        setAddressId((current) => current || items.find((item) => item.is_default)?.id || items[0]?.id || '');
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof ApiError ? cause.message : 'Không thể tải địa chỉ giao hàng.');
      })
      .finally(() => { if (active) setAddressesLoading(false); });
    return () => { active = false; };
  }, []);

  const shipping = shippingMethods.find((item) => item.id === shippingId) ?? shippingMethods[0];
  const totals = useMemo(() => getCheckoutTotals(lines, shipping, '', []), [lines, shipping]);

  const placeOrder = async () => {
    setError('');
    if (!addressId || !addresses.some((item) => item.id === addressId) || !lines.length) {
      setError('Vui lòng chọn địa chỉ nhận hàng và ít nhất một sản phẩm.');
      return;
    }
    if (paymentId !== 'cod') {
      setError('Hiện chỉ hỗ trợ thanh toán khi nhận hàng (COD).');
      return;
    }
    setSubmitting(true);
    try {
      const order = await ordersService.checkout({
        address_id: addressId,
        payment_method: 'COD',
        cart_item_ids: lines.map((line) => line.cartItemId ?? line.key),
      });
      await shop.refreshCart();
      shop.clearSelectedCheckout();
      navigate(`/orders/${order.id}/success`, { replace: true });
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Không thể tạo đơn hàng. Vui lòng thử lại.');
    } finally {
      setSubmitting(false);
    }
  };

  return {
    totals, addresses, addressesLoading, addressId, setAddressId,
    shippingId, setShippingId, paymentId, setPaymentId,
    error, submitting, placeOrder,
  };
}
