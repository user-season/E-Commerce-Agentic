import { ShoppingBag } from 'lucide-react';
import { vnd } from '../../../data/store';
import type { getCheckoutTotals } from '../utils/checkoutTotals';
export function CheckoutOrderItems({totals}:{totals:ReturnType<typeof getCheckoutTotals>}){return <section className="checkout-card"><h2><ShoppingBag size={20}/> Sản phẩm đặt mua ({totals.quantity})</h2>{totals.lines.map(line=><div className="checkout-line" key={line.key}><img src={line.product.image} alt={line.product.name}/><div><strong>{line.product.name}</strong><small>{line.variant.label} · SL: {line.quantity}</small></div><b>{vnd(line.lineTotal)}</b></div>)}</section>}
