import type { Product } from "../../data/store";
import type {
  ProductPage,
  PublicProductRead,
} from "../../lib/api/services/catalogService";

export const MARKETPLACE_CATALOG_PAGE_SIZE = 100;

/** Load every API listing page. A failed page rejects the whole operation. */
export async function loadAllListingProducts(
  listPage: (params: { page: number; page_size: number }) => Promise<ProductPage>,
): Promise<PublicProductRead[]> {
  const firstPage = await listPage({ page: 1, page_size: MARKETPLACE_CATALOG_PAGE_SIZE });
  const remainingPageNumbers = Array.from(
    { length: Math.max(0, firstPage.total_pages - 1) },
    (_, index) => index + 2,
  );
  const remainingPages = await Promise.all(
    remainingPageNumbers.map((page) =>
      listPage({ page, page_size: MARKETPLACE_CATALOG_PAGE_SIZE }),
    ),
  );
  return [firstPage, ...remainingPages].flatMap((page) => page.items);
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
