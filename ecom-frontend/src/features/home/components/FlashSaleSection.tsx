import { Link } from 'react-router';
import { ArrowRight } from 'lucide-react';
import { useMarketplace } from '../../../app/providers/MarketplaceProvider';
import { ProductCard } from '../../../components/product/ProductCard';
import { useCountdown } from '../hooks/useCountdown';
export function FlashSaleSection(){const {publicProducts:products}=useMarketplace();const time=useCountdown();return <section className="sale-section" id="flash-sale"><div className="container"><div className="sale-top"><div><span className="eyebrow light">ƯU ĐÃI CÓ HẠN</span><h2>Flash Sale ✳</h2><p>Chọn những sản phẩm yêu thích với giá ưu đãi.</p></div><div className="timer"><span>Đếm ngược minh họa</span><div className="timer-numbers">{time.map((v,i)=><span key={i}>{v}{i<2&&<i>:</i>}</span>)}</div></div></div><div className="sale-products">{products.filter(p=>p.originalPrice).slice(0,4).map(p=><ProductCard product={p} key={p.id}/>)}</div><div className="center"><Link to="/products?sort=price-asc" className="btn btn-outline-white">Xem ưu đãi <ArrowRight size={17}/></Link></div></div></section>}
