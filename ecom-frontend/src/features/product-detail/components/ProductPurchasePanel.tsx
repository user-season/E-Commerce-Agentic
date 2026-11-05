import { Heart, Minus, Plus, ShieldCheck, ShoppingBag, Star, Truck } from 'lucide-react';
import { useNavigate } from 'react-router';
import { vnd, type Product } from '../../../data/store';
import { useShop } from '../../../app/providers/ShopProvider';
import { useProductOptions } from '../hooks/useProductOptions';
export function ProductPurchasePanel({product}:{product:Product}){
  const shop=useShop();const navigate=useNavigate();const {variant,quantity,selectVariant,setQuantity}=useProductOptions(product.variants);
  const loved=shop.wishlist.includes(product.id);
  const add=()=>{if(variant)shop.addItem(product.id,quantity,variant.id,product)};
  return <section className="detail-purchase"><span className="detail-kicker">{product.category} / NAOH SELECTION</span><h1>{product.name}</h1>
    <div className="detail-rating"><Star size={17} fill="currentColor"/><b>{product.rating}</b><span>({product.reviews} đánh giá)</span><span className="detail-rating-sep">|</span><span>Mã: NA-{String(product.id).padStart(4,'0')}</span></div>
    <div className="detail-price"><strong>{vnd(product.price+(variant?.priceDelta??0))}</strong>{product.originalPrice&&<del>{vnd(product.originalPrice+(variant?.priceDelta??0))}</del>}</div>
    <p className="detail-short-description">{product.description}</p>
    <div className="detail-variant-label"><b>Chọn phiên bản / SKU</b><span>{variant?.label??'Tạm hết hàng'}</span></div>
    <div className="detail-variants">{product.variants.map(v=><button key={v.id} disabled={v.stock===0} className={variant?.id===v.id?'active':''} aria-pressed={variant?.id===v.id} onClick={()=>selectVariant(v.id)}>{v.label}<small>{v.stock===0?'Hết hàng':`Còn ${v.stock}`}</small></button>)}</div>
    <div className="detail-quantity-label"><b>Số lượng</b><span>{variant?`Tồn khả dụng: ${variant.stock}`:'Không còn SKU khả dụng'}</span></div>
    <div className="detail-actions"><div className="detail-quantity"><button disabled={quantity<=1||!variant} onClick={()=>setQuantity(quantity-1)} aria-label="Giảm"><Minus size={16}/></button><output>{quantity}</output><button disabled={!variant||quantity>=variant.stock} onClick={()=>setQuantity(quantity+1)} aria-label="Tăng"><Plus size={16}/></button></div><button className="detail-add" disabled={!variant} onClick={add}><ShoppingBag size={17}/> Thêm vào giỏ</button><button className={`detail-like ${loved?'active':''}`} onClick={()=>shop.toggleWishlist(product.id)} aria-label="Yêu thích"><Heart fill={loved?'currentColor':'none'}/></button></div>
    <button className="buy-now" disabled={!variant} onClick={()=>{add();navigate('/cart')}}>Đi tới giỏ hàng →</button>
    <div className="detail-promises"><div><Truck size={21}/><span><b>Giao hàng toàn quốc</b><small>Phí giao hàng tính ở Checkout</small></span></div><div><ShieldCheck size={21}/><span><b>Đặt hàng demo</b><small>Chưa có giao dịch thật</small></span></div></div>
  </section>;
}
