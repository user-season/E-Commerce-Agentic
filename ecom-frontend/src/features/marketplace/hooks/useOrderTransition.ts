import {useMarketplace} from '../../../app/providers/MarketplaceProvider';
import type {DemoOrder} from '../../../app/providers/ShopProvider';
/** UI demo state transitions. Production must use an atomic backend transaction. */
export function useOrderTransition(){const market=useMarketplace();return (order:DemoOrder,next:string,actor='demo')=>{
  const prev=market.orderStatuses[order.id]??'Chờ xác nhận';
  if(prev==='Đã hủy'&&next!=='Đã hủy')return;
  if(next==='Đã hủy'&&prev!=='Đã hủy'){
    market.setProducts(products=>products.map(product=>({...product,variants:product.variants.map(variant=>{
      const returned=order.lines.filter(l=>l.productId===product.id&&l.variantId===variant.id).reduce((sum,l)=>sum+l.quantity,0);
      return returned?{...variant,stock:variant.stock+returned}:variant;
    })})));
  }
  market.setOrderStatuses(s=>({...s,[order.id]:next}));
  market.setNotifications(s=>[{id:`status-${order.id}-${Date.now()}`,title:'Trạng thái đơn hàng thay đổi',body:`${order.id}: ${next} (demo)`,read:false,createdAt:new Date().toISOString()},...s]);
  market.record(`${actor}: ${order.id} → ${next}`);
}}
