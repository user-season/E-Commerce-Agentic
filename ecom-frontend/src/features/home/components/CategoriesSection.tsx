import { ArrowRight } from "lucide-react";
import { Link } from "react-router";
import { useMarketplace } from "../../../app/providers/MarketplaceProvider";

const DEFAULT_CATEGORY_IMG =
  'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120" viewBox="0 0 24 24" fill="none" stroke="%23999" stroke-width="1.5"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>';

export function CategoriesSection() {
  const m = useMarketplace();
  const entries = m.categories.map((name) => ({
    id: name,
    name,
    image: DEFAULT_CATEGORY_IMG,
  }));

  if (entries.length === 0) {
    return null;
  }

  return (
    <section className="section container" id="categories">
      <div className="section-heading">
        <div>
          <span className="eyebrow">DANH MỤC NỔI BẬT</span>
          <h2>Mua sắm theo danh mục</h2>
          <p>Khám phá các sản phẩm phù hợp với nhu cầu của bạn.</p>
        </div>
        <Link className="section-more" to="/products">
          Tất cả sản phẩm <ArrowRight size={16} />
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
              <img src={cat.image} alt={cat.name} loading="lazy" />
            </div>
            <h3>{cat.name}</h3>
            <span>
              {m.publicProducts.filter((p) => p.category === cat.name).length}{" "}
              sản phẩm
            </span>
            <div className="cat-arrow">
              <ArrowRight size={16} />
            </div>
          </Link>
        ))}
      </div>
    </section>
  );
}
