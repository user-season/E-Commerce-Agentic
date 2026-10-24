import type { CartLine } from '../../../app/providers/ShopProvider';
import { type ShippingMethod } from '../../../data/checkout';
import type {Voucher} from '../../../data/marketplace';
export function getCheckoutTotals(lines:CartLine[],shipping:ShippingMethod,voucherCode:string,vouchers:Voucher[]=[]){
  const subtotal=lines.reduce((sum,line)=>sum+line.lineTotal,0);
  const voucher=vouchers.find(v=>v.code===voucherCode.trim().toUpperCase() && v.active && new Date(v.expires+'T23:59:59')>=new Date() && (!v.shopId || lines.some(l=>l.product.sellerId===v.shopId)));
  const voucherSubtotal=voucher?.shopId?lines.filter(l=>l.product.sellerId===voucher.shopId).reduce((sum,l)=>sum+l.lineTotal,0):subtotal;
  const eligible=Boolean(voucher&&voucherSubtotal>=voucher.minSpend);
  const discount=eligible&&voucher?Math.min(subtotal,voucher.discount):0;
  const shippingFee=subtotal===0||(shipping.freeFrom!==undefined&&subtotal>=shipping.freeFrom)?0:shipping.fee;
  return {lines,subtotal,discount,shippingFee,total:subtotal-discount+shippingFee,voucher,eligible,quantity:lines.reduce((sum,line)=>sum+line.quantity,0)};
}
