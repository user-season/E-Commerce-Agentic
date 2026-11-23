import type { Product } from "../../data/store";
import type {
  ProductPage,
  PublicProductDetail,
  PublicProductRead,
} from "../../lib/api/services/catalogService";

export const MARKETPLACE_CATALOG_PAGE_SIZE = 100;

/** Load the initial bounded page. Individual products are fetched when a screen needs them. */
export async function loadInitialListingProducts(
  listPage: (params: { page: number; page_size: number }) => Promise<ProductPage>,
): Promise<PublicProductRead[]> {
  const firstPage = await listPage({ page: 1, page_size: MARKETPLACE_CATALOG_PAGE_SIZE });
  return firstPage.items;
}

export function mapProductDetail(
  product: PublicProductDetail,
  categoryNames: Map<string, string>,
): Product {
  const minPrice = Number(product.min_price);
  return {
    id: product.id,
    slug: product.slug,
    name: product.name,
    category: categoryNames.get(product.category_id) ?? product.category_id,
    brand: product.shop_name,
    image: product.images[0]?.url ?? product.thumbnail_url ?? "",
    gallery: product.images.map((image) => image.url),
    price: minPrice,
    rating: product.average_rating,
    reviews: product.review_count,
    createdAt: product.created_at ?? "",
    sellerId: product.shop_id,
    description: product.description ?? "",
    highlights: [],
    specifications: [],
    variants: product.variants.map((variant) => ({
      id: variant.id,
      label: Object.entries(variant.attributes).map(([key, value]) => `${key}: ${value}`).join(" / ") || variant.sku,
      priceDelta: Number(variant.price) - minPrice,
      stock: variant.available_quantity,
    })),
  };
}

export function mapListingSummary(
  product: PublicProductRead,
  categoryNames: Map<string, string>,
): Product {
  return {
    id: product.id,
    slug: product.slug,
    name: product.name,
    category: categoryNames.get(product.category_id) ?? product.category_id,
    brand: product.shop_name,
    image: product.thumbnail_url ?? "",
    gallery: product.thumbnail_url ? [product.thumbnail_url] : [],
    // The listing API guarantees min_price, but selected_variant may not be the
    // lowest-priced variant. Keep the summary price, not a fabricated SKU price.
    price: product.min_price,
    rating: 0,
    reviews: 0,
    createdAt: product.created_at ?? "",
    sellerId: product.shop_id,
    description: "",
    highlights: [],
    specifications: [],
    variants: [],
    summaryOnly: true,
  };
}
