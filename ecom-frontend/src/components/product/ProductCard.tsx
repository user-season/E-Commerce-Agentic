import { Heart, ShoppingBag, Star } from 'lucide-react';
import { Link } from 'react-router';
import { defaultVariant, vnd, type Product } from '../../data/store';
import { useShop } from '../../app/providers/ShopProvider';
export function ProductCard({product}:{product:Product}){
  const shop=useShop();const inStock=Boolean(defaultVariant(product));const loved=shop.wishlist.includes(product.id);
  return <article className="product-card"><div className="product-photo"><Link to={`/products/${product.id}`}><img src={product.image} loading="lazy" alt={product.name}/></Link>{product.tag&&<span className={`product-tag ${product.tag.startsWith('-')?'discount':''}`}>{product.tag}</span>}
    <button className={`product-heart ${loved?'loved':''}`} aria-label={loved?'Bỏ yêu thích':'Yêu thích'} onClick={()=>shop.toggleWishlist(product.id)}><Heart size={18} fill={loved?'currentColor':'none'}/></button>
    {product.summaryOnly
      ? <Link className="add-cart" to={`/products/${product.id}`}><ShoppingBag size={16}/>Xem sản phẩm</Link>
      : <button className="add-cart" disabled={!inStock} onClick={()=>{const variant=defaultVariant(product);if(variant)shop.addItem(product.id,1,variant.id,product)}}><ShoppingBag size={16}/>{inStock?'Thêm vào giỏ':'Hết hàng'}</button>}
  </div><div className="product-info"><span className="product-category">{product.category} / {product.brand}</span><Link to={`/products/${product.id}`}><h3>{product.name}</h3></Link><div className="rating"><Star size={13} fill="currentColor"/><strong>{product.rating}</strong><span>({product.reviews} đánh giá)</span></div><div className="product-prices"><b>{product.summaryOnly?'Từ ':''}{vnd(product.price)}</b>{product.originalPrice&&<del>{vnd(product.originalPrice)}</del>}</div></div></article>;
}
