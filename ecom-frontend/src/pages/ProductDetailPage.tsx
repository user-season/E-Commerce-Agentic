import { useEffect, useRef, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router';
import { ArrowRight, ChevronRight } from 'lucide-react';
import { useProduct } from '../hooks/useProduct';
import { useAuth } from '../app/providers/AuthProvider';
import { useMarketplace } from '../app/providers/MarketplaceProvider';
import { resolveCategoryLabel } from '../features/product-detail/utils/categoryLabel';
import { formatVariantLabel } from '../features/product-detail/utils/formatAttributes';
import type { Product, Variant } from '../data/store';
import { ProductGallery } from '../features/product-detail/components/ProductGallery';
import { ProductPurchasePanel } from '../features/product-detail/components/ProductPurchasePanel';
import { ProductShopCard } from '../features/product-detail/components/ProductShopCard';
import {
  ProductReviewInformation,
  type ProductInfoTab,
} from '../features/reviews/ProductReviewInformation';
import { useProductReviews } from '../features/reviews/useProductReviews';
import { RelatedProducts } from '../features/product-detail/components/RelatedProducts';
import { useErrorToast } from '../lib/toast';

function mapDetail(data: NonNullable<ReturnType<typeof useProduct>['product']>): Product {
  const minPrice = Number(data.min_price);
  if (!Number.isFinite(minPrice) || minPrice < 0) throw new Error('Giá sản phẩm không hợp lệ.');
  return {
    id: data.id,
    slug: data.slug,
    name: data.name,
    category: data.category_name || data.category_id,
    brand: data.brand_name ?? '',
    image: data.thumbnail_url ?? '',
    gallery: data.images.map((image) => image.url),
    price: minPrice,
    rating: data.average_rating ?? 0,
    reviews: data.review_count ?? 0,
    createdAt: data.created_at ?? '',
    sellerId: data.shop_id,
    description: data.description ?? '',
    highlights: [],
    specifications: [],
    variants: data.variants.map((variant): Variant => ({
      id: variant.id,
      label: formatVariantLabel(variant.attributes, variant.sku),
      priceDelta: Number(variant.price) - minPrice,
      stock: variant.available_quantity,
    })),
  };
}

export default function ProductDetailPage() {
  const { productId } = useParams();
  const [searchParams] = useSearchParams();
  const auth = useAuth();
  const requestedTab = searchParams.get('tab');
  const requestedOrderItemId = searchParams.get('orderItemId') ?? undefined;
  const openReviewsDirectly = requestedTab === 'reviews' || Boolean(requestedOrderItemId);

  const { product: data, loading, error, refetch } = useProduct(productId);
  useErrorToast(error, { id: 'product-detail-error' });
  const { categoryNamesById } = useMarketplace();
  const reviewState = useProductReviews(productId);
  const [selectedVariantId, setSelectedVariantId] = useState<string>('');
  const [activeInfoTab, setActiveInfoTab] = useState<ProductInfoTab>(
    openReviewsDirectly ? 'reviews' : 'description',
  );
  const infoSectionRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!data) {
      setSelectedVariantId('');
      return;
    }
    const preferred =
      data.variants.find((v) => v.id === data.selected_variant?.id && v.available_quantity > 0) ??
      data.variants.find((v) => v.available_quantity > 0) ??
      data.variants[0];
    setSelectedVariantId(preferred?.id ?? '');
    setActiveInfoTab(openReviewsDirectly ? 'reviews' : 'description');
    if (openReviewsDirectly) {
      window.requestAnimationFrame(() => {
        infoSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    }
  }, [data, openReviewsDirectly]);

  if (loading) {
    return (
      <main className="container detail-not-found" role="status">
        <p>Đang tải sản phẩm...</p>
      </main>
    );
  }
  if (error || !data) {
    return (
      <main className="container detail-not-found" role={error ? 'alert' : undefined}>
        <h1>{error ? 'Không thể tải sản phẩm' : 'Không tìm thấy sản phẩm'}</h1>
        <p>{error ?? 'Sản phẩm không tồn tại hoặc chưa được duyệt.'}</p>
        {error && (
          <button type="button" onClick={refetch}>
            Thử lại
          </button>
        )}
        <Link to="/products" className="btn btn-dark">
          Quay lại sản phẩm <ArrowRight size={17} />
        </Link>
      </main>
    );
  }

  const product = mapDetail(data);
  product.rating = reviewState.count > 0 ? reviewState.rating : data.average_rating;
  product.reviews = reviewState.count > 0 ? reviewState.count : data.review_count;
  product.category =
    data.category_name || resolveCategoryLabel(data.category_id, categoryNamesById);

  const jumpToReviews = () => {
    setActiveInfoTab('reviews');
    infoSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <main className="detail-page container">
      <nav className="detail-breadcrumb" aria-label="Đường dẫn sản phẩm">
        <Link to="/">Trang chủ</Link>
        <ChevronRight size={14} />
        <Link to="/products">Sản phẩm</Link>
        <ChevronRight size={14} />
        <Link to={`/products?category_id=${encodeURIComponent(data.category_id)}`}>
          {product.category}
        </Link>
        <ChevronRight size={14} />
        <span>{product.name}</span>
      </nav>

      <div className="detail-main">
        <ProductGallery
          key={product.id}
          images={product.gallery}
          imageItems={data.images}
          activeVariantId={selectedVariantId}
          alt={product.name}
          video={product.video}
        />
        <ProductPurchasePanel
          key={product.id}
          product={product}
          detail={data}
          selectedVariantId={selectedVariantId}
          onSelectVariant={setSelectedVariantId}
          onJumpToReviews={jumpToReviews}
          reviewsLoading={reviewState.loading}
          reviewsError={!!reviewState.error}
        />
      </div>

      <ProductShopCard shopId={data.shop_id} shopName={data.shop_name} shop={data.shop} />

      <div ref={infoSectionRef}>
        <ProductReviewInformation
          key={product.id}
          product={product}
          detail={data}
          shopName={data.shop_name}
          reviewState={reviewState}
          selectedVariantId={selectedVariantId}
          onSelectVariant={setSelectedVariantId}
          activeTab={activeInfoTab}
          onTabChange={setActiveInfoTab}
          isAuthenticated={auth.isAuthenticated}
          authLoading={auth.status === 'loading'}
          initialOrderItemId={requestedOrderItemId}
          onReviewSubmitted={reviewState.refetch}
        />
      </div>

      <RelatedProducts product={product} />
    </main>
  );
}
