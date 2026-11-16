import { useEffect, useState } from 'react';
import { useAuth } from '../../../app/providers/AuthProvider';
import { useMarketplace } from '../../../app/providers/MarketplaceProvider';
import { mapListingSummary } from '../../../app/providers/marketplaceCatalog';
import { ProductCard } from '../../../components/product/ProductCard';
import { recommendationService, type CustomerRecommendations } from '../../../lib/api';
import type { Product } from '../../../data/store';

type RecommendationState = {
  userId: string;
  products: Product[];
  error: boolean;
};

export function RecommendedSection() {
  const { status, user, isCustomer } = useAuth();
  const { categoryNamesById } = useMarketplace();
  const [result, setResult] = useState<RecommendationState | null>(null);
  const [requestUserId, setRequestUserId] = useState<string | undefined>();
  const userId = status === 'authenticated' && isCustomer ? user?.id : undefined;

  useEffect(() => {
    if (!userId) {
      setRequestUserId(undefined);
      setResult(null);
      return;
    }

    let active = true;
    setRequestUserId(userId);
    setResult(null);
    recommendationService.getCustomerRecommendations()
      .then((data: CustomerRecommendations) => {
        if (!active) return;
        setResult({
          userId,
          products: data.items.slice(0, 8).map(({ product }) =>
            mapListingSummary(product, new Map(Object.entries(categoryNamesById))),
          ),
          error: false,
        });
      })
      .catch(() => {
        if (active) setResult({ userId, products: [], error: true });
      });

    return () => { active = false; };
  }, [userId, categoryNamesById]);

  if (!userId || requestUserId !== userId || result?.userId !== userId) return null;

  if (!userId || result?.userId !== userId) return null;
  if (result.error) {
    return (
      <section className="section container" aria-labelledby="recommended-title">
        <div className="section-heading">
          <div>
            <span className="eyebrow">DÀNH RIÊNG CHO BẠN</span>
            <h2 id="recommended-title">Gợi ý dành cho bạn</h2>
          </div>
        </div>
        <p role="status">Gợi ý sản phẩm hiện chưa khả dụng. Vui lòng thử lại sau.</p>
      </section>
    );
  }
  if (!result?.products.length) return null;

  return (
    <section className="section container" aria-labelledby="recommended-title">
      <div className="section-heading">
        <div>
          <span className="eyebrow">DÀNH RIÊNG CHO BẠN</span>
          <h2 id="recommended-title">Gợi ý dành cho bạn</h2>
          <p>Khám phá những sản phẩm phù hợp với bạn.</p>
        </div>
      </div>
      <div className="product-grid">
        {result.products.map((product) => <ProductCard product={product} key={product.id} />)}
      </div>
    </section>
  );
}
