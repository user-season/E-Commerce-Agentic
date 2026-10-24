import { CreditCard } from 'lucide-react';
import { paymentMethods } from '../../../data/checkout';
type Props = { selected: string; onChange: (id: string) => void };
export function PaymentSection({ selected, onChange }: Props) {
  return <section className="checkout-card"><h2><CreditCard size={20}/> Phương thức thanh toán</h2><div className="checkout-options">{paymentMethods.map(m => <label className="checkout-option" key={m.id}><input disabled={!m.enabled} type="radio" name="payment" checked={m.id === selected} onChange={() => onChange(m.id)}/><span><strong>{m.title}</strong><small>{m.description}{!m.enabled && " · Chưa hỗ trợ"}</small></span></label>)}</div></section>;
}
