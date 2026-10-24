import { Truck } from 'lucide-react';
import { shippingMethods } from '../../../data/checkout';
import { vnd } from '../../../data/store';
type Props = { selected: string; onChange: (id: string) => void };
export function ShippingSection({ selected, onChange }: Props) {
  return <section className="checkout-card"><h2><Truck size={20}/> Phương thức vận chuyển</h2><div className="checkout-options">{shippingMethods.map(m => <label className="checkout-option" key={m.id}><input type="radio" name="shipping" checked={m.id === selected} onChange={() => onChange(m.id)}/><span><strong>{m.title}</strong><small>{m.description}</small></span><b>{vnd(m.fee)}</b></label>)}</div></section>;
}
