import { Link } from 'react-router';
import { Minus, Plus, Trash2 } from 'lucide-react';
import type { CartLine } from '../../../app/providers/ShopProvider';
import { vnd } from '../../../data/store';
type Props={line:CartLine;selected:boolean;onSelect:(checked:boolean)=>void;onQuantityChange:(qty:number)=>void;onRemove:()=>void;disableIncrease?:boolean};
export function CartItemRow({line,selected,onSelect,onQuantityChange,onRemove,disableIncrease=false}:Props){
  return <article className="cart-page-row"><label className="cart-page-check"><input type="checkbox" checked={selected} onChange={e=>onSelect(e.target.checked)} aria-label={`Chọn ${line.product.name} - ${line.variant.label}`}/></label>
    <Link to={`/products/${line.productId}`} className="cart-page-image"><img src={line.product.image} alt={line.product.name}/></Link>
    <div className="cart-page-description"><span>{line.product.category}</span><Link to={`/products/${line.productId}`}><h3>{line.product.name}</h3></Link><p>SKU: {line.variant.label} · Còn {line.variant.stock} sản phẩm</p><button className="cart-page-remove" onClick={onRemove}><Trash2 size={14}/> Xóa</button></div>
    <div className="cart-page-control"><strong>{vnd(line.unitPrice)}</strong><div className="cart-page-counter"><button onClick={()=>onQuantityChange(line.quantity-1)} aria-label="Giảm"><Minus size={14}/></button><output>{line.quantity}</output><button onClick={()=>onQuantityChange(line.quantity+1)} disabled={disableIncrease||line.quantity>=Math.min(line.variant.stock,99)} aria-label="Tăng"><Plus size={14}/></button></div><span>{vnd(line.lineTotal)}</span></div>
  </article>;
}
