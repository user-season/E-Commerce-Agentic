import { useState } from 'react';
import { Star, Store } from 'lucide-react';
import { type Product } from '../../../data/store';
import {useMarketplace} from '../../../app/providers/MarketplaceProvider';
import {Link} from 'react-router';
type Tab='description'|'specifications'|'reviews';
export function ProductInformation({product}:{product:Product}){
  const [tab,setTab]=useState<Tab>('description');const m=useMarketplace();const seller=m.shops.find(x=>x.id===product.sellerId);const reviews=m.reviews.filter(x=>x.productId===product.id&&x.status==='visible');
  return <section className="detail-info" aria-label="Thông tin sản phẩm"><div className="detail-tabs" role="tablist">{([['description','Mô tả'],['specifications','Thông số'],['reviews','Đánh giá']] as [Tab,string][]).map(([id,label])=><button key={id} role="tab" aria-selected={tab===id} className={tab===id?'active':''} onClick={()=>setTab(id)}>{label}</button>)}</div>
    {tab==='description'&&<div className="detail-prose"><h2>Chi tiết sản phẩm</h2><p>{product.description}</p><ul>{product.highlights.map(h=><li key={h}>{h}</li>)}</ul></div>}
    {tab==='specifications'&&<div className="detail-prose"><h2>Thông số sản phẩm</h2><dl className="detail-specs">{product.specifications.map(s=><div key={s.label}><dt>{s.label}</dt><dd>{s.value}</dd></div>)}</dl></div>}
    {tab==='reviews'&&<div className="detail-prose"><h2>Đánh giá khách hàng</h2><div className="detail-reviews"><Star fill="currentColor"/><strong>{product.rating}/5</strong><span>{product.reviews} đánh giá (thống kê mẫu)</span></div>{reviews.length?reviews.map(r=><div className="detail-review-item" key={r.id}><strong>{r.author} · {r.rating}/5 ★</strong><p>{r.comment}</p>{r.mediaName&&<small>Tệp đính kèm: {r.mediaName}</small>}{r.reply&&<small>Phản hồi cửa hàng: {r.reply}</small>}</div>):<p>Chưa có đánh giá chi tiết nào.</p>}</div>}
    {seller&&<div className="detail-seller"><Store size={27}/><div><Link to={`/shops/${seller.id}`}><b>{seller.name}</b></Link><span>★ {seller.rating} · Cửa hàng NAOH</span></div><span className="detail-demo-badge">Gian hàng demo</span></div>}
  </section>;
}
