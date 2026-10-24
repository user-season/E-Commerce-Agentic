import { useState } from 'react';
import { useNavigate } from 'react-router';
import { paymentMethods, shippingMethods } from '../../../data/checkout';
import {useMarketplace} from '../../../app/providers/MarketplaceProvider';
import { useShop } from '../../../app/providers/ShopProvider';
import { getCheckoutTotals } from '../utils/checkoutTotals';
export function useCheckout(){
  const shop=useShop();const navigate=useNavigate();const {addresses:demoAddresses,vouchers}=useMarketplace();
  const [lines]=useState(shop.selectedCheckoutLines);
  const [addressId,setAddressId]=useState(demoAddresses.find(a=>a.isDefault)?.id??demoAddresses[0]?.id??'');
  const [shippingId,setShippingId]=useState(shippingMethods[0].id);
  const [paymentId,setPaymentIdState]=useState<string>(paymentMethods[0].id);
  const setPaymentId=(id:string)=>setPaymentIdState(id);
  const [voucherCode,setVoucherCode]=useState('');const [error,setError]=useState('');
  const shipping=shippingMethods.find(s=>s.id===shippingId)??shippingMethods[0];
  const totals=getCheckoutTotals(lines,shipping,voucherCode,vouchers);
  const placeDemoOrder=()=>{
    setError('');
    const address=demoAddresses.find(a=>a.id===addressId);
    const payment=paymentMethods.find(p=>p.id===paymentId);
    if(!address||!payment||!lines.length){setError('Thiếu địa chỉ, phương thức thanh toán hoặc giỏ hàng trống.');return}
    if(!payment.enabled){setError('Chỉ có COD ở chế độ mô phỏng.');return}
    if(voucherCode.trim()&&!totals.eligible){setError('Voucher không hợp lệ hoặc chưa đủ giá trị đơn hàng.');return}
    const order=shop.placeDemoOrder({addressId,shippingId,paymentId,voucherCode:totals.eligible?voucherCode.toUpperCase():'' ,subtotal:totals.subtotal,discount:totals.discount,shippingFee:totals.shippingFee,total:totals.total},lines);
    navigate(`/orders/${order.id}/success`,{replace:true});
  };
  return {totals,addressId,setAddressId,shippingId,setShippingId,paymentId,setPaymentId,voucherCode,setVoucherCode,error,placeDemoOrder};
}
