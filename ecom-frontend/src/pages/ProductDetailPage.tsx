import { Link, useParams } from 'react-router';
import { ArrowRight, ChevronRight } from 'lucide-react';
import { useMarketplace } from '../app/providers/MarketplaceProvider';
import { ProductGallery } from '../features/product-detail/components/ProductGallery';
import { ProductPurchasePanel } from '../features/product-detail/components/ProductPurchasePanel';
import { ProductInformation } from '../features/product-detail/components/ProductInformation';
import { RelatedProducts } from '../features/product-detail/components/RelatedProducts';

export default function ProductDetailPage() {
  const { productId } = useParams();
  const market = useMarketplace();
  const product = market.publicProducts.find((p) => String(p.id) === String(productId));

  if (!product) {
    return (
      <main className="container detail-not-found">
        <h1>Không tìm thấy sản phẩm</h1>
        <p>Sản phẩm không tồn tại hoặc chưa được duyệt trong cơ sở dữ liệu.</p>
        <Link to="/products" className="btn btn-dark">
          Quay lại sản phẩm <ArrowRight size={17} />
        </Link>
      </main>
    );
  }

  return (
    <main className="detail-page container">
      <nav className="detail-breadcrumb">
        <Link to="/">Trang chủ</Link>
        <ChevronRight size={14} />
        <Link to="/products">Sản phẩm</Link>
        <ChevronRight size={14} />
        <span>{product.name}</span>
      </nav>
      <div className="detail-main">
        <ProductGallery
          key={product.id}
          images={product.gallery}
          alt={product.name}
          video={product.video}
        />
        <ProductPurchasePanel key={product.id} product={product} />
      </div>
      <ProductInformation key={product.id} product={product} />
      <RelatedProducts product={product} />
    </main>
  );
}
