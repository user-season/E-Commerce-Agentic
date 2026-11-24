import { useEffect, useState } from 'react';
import { Link } from 'react-router';
import { ArrowRight } from 'lucide-react';
import { type Product } from '../../../data/store';
import { useMarketplace } from '../../../app/providers/MarketplaceProvider';
import { mapListingSummary } from '../../../app/providers/marketplaceCatalog';
import { ProductCard } from '../../../components/product/ProductCard';
import { recommendationService } from '../../../lib/api';

type RelatedState = {
  productId: string;
  strategy: string;
  products: Product[];
};

export function RelatedProducts({ product }: { product: Product }) {
  const { publicProducts: products, categoryNamesById } = useMarketplace();
  const [remote, setRemote] = useState<RelatedState | null>(null);
  const productId = String(product.id);

  useEffect(() => {
    let active = true;
    recommendationService.getProductRecommendations(productId, 4)
      .then((data) => {
        if (!active) return;
        const categoryMap = new Map(Object.entries(categoryNamesById));
        setRemote({
          productId,
          strategy: data.strategy,
          products: data.items
            .slice(0, 4)
            .map(({ product: item }) => mapListingSummary(item, categoryMap)),
        });
      })
      .catch(() => {
        if (active) setRemote(null);
      });
    return () => { active = false; };
  }, [productId, categoryNamesById]);

  const fallbackRelated = [
    ...products.filter((p) => String(p.id) !== productId && p.category === product.category),
    ...products.filter((p) => String(p.id) !== productId && p.category !== product.category),
  ].slice(0, 4);

  const useRemote = remote?.productId === productId && remote.products.length > 0;
  const related = useRemote ? remote.products : fallbackRelated;
  const heading = !useRemote || remote.strategy === 'popularity_fallback'
    ? 'Sản phẩm liên quan'
    : remote.strategy === 'hybrid'
      ? 'Thường được mua cùng & tương tự'
      : 'Sản phẩm tương tự';

  if (related.length === 0) {
    return null;
  }

  return (
    <section className="detail-related">
      <div className="detail-section-head">
        <div>
          <span className="detail-kicker">CÓ THỂ BẠN SẼ THÍCH</span>
          <h2>{heading}</h2>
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
