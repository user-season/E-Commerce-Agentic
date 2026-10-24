import type { CartLine } from '../../../app/providers/ShopProvider';
export function calculateCartTotals(lines:CartLine[]){
  const subtotal=lines.reduce((sum,line)=>sum+line.lineTotal,0);
  const originalTotal=lines.reduce((sum,line)=>sum+(line.product.originalPrice??line.product.price)*line.quantity+line.variant.priceDelta*line.quantity,0);
  const shippingEstimate=subtotal===0||subtotal>=499000?0:30000;
  return {subtotal,savings:Math.max(0,originalTotal-subtotal),shippingEstimate,total:subtotal+shippingEstimate,count:lines.reduce((sum,line)=>sum+line.quantity,0)};
}
