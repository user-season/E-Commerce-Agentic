import { Link } from 'react-router';
import { ArrowRight } from 'lucide-react';
import { type Product } from '../../../data/store';
import { useMarketplace } from '../../../app/providers/MarketplaceProvider';
import { ProductCard } from '../../../components/product/ProductCard';

export function RelatedProducts({ product }: { product: Product }) {
  const { publicProducts: products } = useMarketplace();
  const related = [
    ...products.filter((p) => String(p.id) !== String(product.id) && p.category === product.category),
    ...products.filter((p) => String(p.id) !== String(product.id) && p.category !== product.category),
  ].slice(0, 4);

  if (related.length === 0) {
    return null;
  }

  return (
    <section className="detail-related">
      <div className="detail-section-head">
        <div>
          <span className="detail-kicker">CÓ THỂ BẠN SẼ THÍCH</span>
          <h2>Sản phẩm liên quan</h2>
        </div>
        <Link to="/products">
          Xem tất cả <ArrowRight size={16} />
        </Link>
      </div>
      <div className="detail-related-grid">
        {related.map((p) => (
          <ProductCard key={p.id} product={p} />
        ))}
      </div>
    </section>
  );
}
