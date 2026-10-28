import { useState } from 'react';
import { Link } from 'react-router';
import { ArrowRight } from 'lucide-react';
import { useMarketplace } from '../../../app/providers/MarketplaceProvider';
import { ProductCard } from '../../../components/product/ProductCard';

export function FeaturedSection() {
  const { publicProducts: products, categories } = useMarketplace();
  const [tab, setTab] = useState('Tất cả');

  const tabs = ['Tất cả', ...categories.slice(0, 5)];
  const visible = products
    .filter((p) => tab === 'Tất cả' || p.category === tab)
    .slice(0, 8);

  return (
    <section className="section container" id="featured">
      <div className="section-heading">
        <div>
          <span className="eyebrow">ĐƯỢC YÊU THÍCH NHẤT</span>
          <h2>Sản phẩm nổi bật</h2>
          <p>Những lựa chọn chất lượng cho phong cách sống của bạn.</p>
        </div>
        <Link className="section-more" to="/products">
          Xem tất cả <ArrowRight size={16} />
        </Link>
      </div>

      {tabs.length > 1 && (
        <div className="filter-tabs">
          {tabs.map((item) => (
            <button
              key={item}
              className={tab === item ? 'active' : ''}
              onClick={() => setTab(item)}
            >
              {item}
            </button>
          ))}
        </div>
      )}

      {visible.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '48px 0', color: 'var(--text-secondary)' }}>
          <p>Chưa có sản phẩm nào trong hệ thống.</p>
        </div>
      ) : (
        <div className="product-grid">
          {visible.map((p) => (
            <ProductCard product={p} key={p.id} />
          ))}
        </div>
      )}
    </section>
  );
}
