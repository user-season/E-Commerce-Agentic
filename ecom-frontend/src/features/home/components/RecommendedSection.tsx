import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";
import { useAuth } from "../../../app/providers/AuthProvider";
import { useMarketplace } from "../../../app/providers/MarketplaceProvider";
import { mapListingSummary } from "../../../app/providers/marketplaceCatalog";
import { ProductCard } from "../../../components/product/ProductCard";
import { recommendationService, type CustomerRecommendations } from "../../../lib/api";
import type { Product } from "../../../data/store";

type RecommendedEntry = {
  product: Product;
  reasonLabel: string | null;
};

type RecommendationState = {
  userId: string;
  strategy: string;
  entries: RecommendedEntry[];
  error: boolean;
};

function formatReasonLabel(reasons: string[]): string | null {
  if (reasons.includes("frequently_bought_together") && reasons.includes("similar_content")) {
    return "Thường mua cùng · Tương tự";
  }
  if (reasons.includes("frequently_bought_together")) {
    return "Thường được mua cùng";
  }
  if (reasons.includes("similar_content")) {
    return "Tương tự sản phẩm bạn đã mua";
  }
  if (reasons.includes("popular")) {
    return "Bán chạy";
  }
  return null;
}

export function RecommendedSection() {
  const { status, user, isCustomer } = useAuth();
  const { categoryNamesById } = useMarketplace();
  const [result, setResult] = useState<RecommendationState | null>(null);
  const [requestUserId, setRequestUserId] = useState<string | undefined>();
  const userId = status === "authenticated" && isCustomer ? user?.id : undefined;

  useEffect(() => {
    if (!userId) {
      setRequestUserId(undefined);
      setResult(null);
      return;
    }

    let active = true;
    setRequestUserId(userId);
    setResult(null);
    recommendationService
      .getCustomerRecommendations()
      .then((data: CustomerRecommendations) => {
        if (!active) return;
        const categoryMap = new Map(Object.entries(categoryNamesById));
        setResult({
          userId,
          strategy: data.strategy,
          entries: data.items.slice(0, 8).map(({ product, reasons }) => ({
            product: mapListingSummary(product, categoryMap),
            reasonLabel: formatReasonLabel(reasons),
          })),
          error: false,
        });
      })
      .catch(() => {
        if (active) setResult({ userId, strategy: "error", entries: [], error: true });
      });

    return () => {
      active = false;
    };
  }, [userId, categoryNamesById]);

  if (!userId || requestUserId !== userId || result?.userId !== userId) return null;

  if (result.error) {
    return (
      <section className="section container" aria-labelledby="recommended-title">
        <div className="section-heading">
          <div>
            <span className="eyebrow">GỢI Ý MUA SẮM</span>
            <h2 id="recommended-title">Gợi ý dành cho bạn</h2>
          </div>
        </div>
        <p role="status">Gợi ý sản phẩm hiện chưa khả dụng. Vui lòng thử lại sau.</p>
      </section>
    );
  }
  if (!result.entries.length) return null;

  const isFallback = result.strategy === "popularity_fallback";
  const eyebrow = isFallback ? "PHỔ BIẾN HIỆN NAY" : "DÀNH RIÊNG CHO BẠN";
  const heading = isFallback ? "Sản phẩm bán chạy" : "Gợi ý dành cho bạn";
  const subtitle = isFallback
    ? "Những sản phẩm được mua nhiều nhất trên NAOH."
    : "Cá nhân hóa dựa trên lịch sử mua hàng đã giao thành công của bạn.";

  return (
    <section className="section container" aria-labelledby="recommended-title">
      <div className="section-heading">
        <div>
          <span className="eyebrow">{eyebrow}</span>
          <h2 id="recommended-title">{heading}</h2>
          <p>{subtitle}</p>
        </div>
      </div>
      <div className="product-grid">
        {result.entries.map(({ product, reasonLabel }) => (
          <div className="recommended-card-wrap" key={product.id}>
            {reasonLabel && (
              <span className="recommended-reason-pill">
                <Sparkles size={12} aria-hidden="true" />
                {reasonLabel}
              </span>
            )}
            <ProductCard product={product} />
          </div>
        ))}
      </div>
    </section>
  );
}
