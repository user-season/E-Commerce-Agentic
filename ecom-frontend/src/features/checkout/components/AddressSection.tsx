import { MapPin } from 'lucide-react';
import {useMarketplace} from '../../../app/providers/MarketplaceProvider';
type Props = { selected: string; onChange: (id: string) => void };
export function AddressSection({ selected, onChange }: Props) {
  const {addresses:demoAddresses}=useMarketplace();
  return <section className="checkout-card"><h2><MapPin size={20}/> Địa chỉ nhận hàng</h2><div className="checkout-options">{demoAddresses.map(a => <label className="checkout-option" key={a.id}><input type="radio" name="address" checked={a.id === selected} onChange={() => onChange(a.id)}/><span><strong>{a.recipient} · {a.phone}</strong><small>{a.line1}, {a.ward}, {a.city}</small>{a.isDefault && <em>Mặc định</em>}</span></label>)}</div><p className="checkout-hint">Địa chỉ được quản lý tại Tài khoản / Sổ địa chỉ (dữ liệu demo).</p></section>;
}
