import { ArrowRight, LayoutGrid } from "lucide-react";
import { Link } from "react-router";
import { useMarketplace } from "../../../app/providers/MarketplaceProvider";

export function CategoriesSection() {
  const { categories, publicProducts } = useMarketplace();

  if (categories.length === 0) {
    return null;
  }

  const entries = categories.slice(0, 6).map((name) => {
    const matching = publicProducts.filter((p) => p.category === name);
    const sampleImage = matching.find((p) => Boolean(p.image))?.image ?? "";
    return {
      id: name,
      name,
      image: sampleImage,
      count: matching.length,
    };
  });

  return (
    <section className="section container" id="categories">
      <div className="section-heading">
        <div>
          <span className="eyebrow">DANH MỤC NỔI BẬT</span>
          <h2>Mua sắm theo danh mục</h2>
          <p>Khám phá nhanh các nhóm sản phẩm được yêu thích nhất tại NAOH.</p>
        </div>
        <Link className="section-more" to="/products">
          Tất cả sản phẩm <ArrowRight size={15} />
        </Link>
      </div>

      <div className="category-grid">
        {entries.map((cat) => (
          <Link
            className="category-card"
            to={`/products?category=${encodeURIComponent(cat.name)}`}
            key={cat.id}
          >
            <div className="category-image">
              {cat.image ? (
                <img src={cat.image} alt={cat.name} loading="lazy" />
              ) : (
                <LayoutGrid
                  size={28}
                  className="category-fallback-icon"
                  aria-hidden="true"
                />
              )}
            </div>
            <h3>{cat.name}</h3>
            {cat.count > 0 && (
              <span className="category-count">{cat.count} sản phẩm</span>
            )}
            <div className="cat-arrow" aria-hidden="true">
              <ArrowRight size={15} />
            </div>
          </Link>
        ))}
      </div>
    </section>
  );
}
