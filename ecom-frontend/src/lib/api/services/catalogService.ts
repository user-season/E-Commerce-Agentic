/**
 * Catalog service – sản phẩm, danh mục, thương hiệu.
 * Tương ứng backend:
 *   GET /products, GET /products/:id
 *   GET /categories, GET /brands
 */
import { apiGet } from "../client";

// ─── Types khớp với backend schemas ─────────────────────────────────────────

export interface CategoryRead {
  id: string;
  name: string;
  slug: string;
  parent_id: string | null;
  is_active: boolean;
}

export interface BrandRead {
  id: string;
  name: string;
  slug: string;
}

export interface VariantRead {
  id: string;
  product_id: string;
  sku: string;
  price: number;
  attributes: Record<string, string>;
  is_active: boolean;
  available_quantity: number;
}

export interface ImageRead {
  id: string;
  product_id: string;
  variant_id: string | null;
  url: string;
  sort_order: number;
}

export interface PublicProductRead {
  id: string;
  shop_id: string;
  shop_name: string;
  name: string;
  slug: string;
  category_id: string;
  min_price: number;
  average_rating: number;
  review_count: number;
  sold_count: number;
  thumbnail_url: string | null;
  selected_variant: VariantRead;
  created_at?: string | null;
  variants?: VariantRead[];
}

export interface ProductPage {
  items: PublicProductRead[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface PublicShopSummary {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  logo_url: string | null;
  product_count: number;
  average_rating: number;
  review_count: number;
  created_at: string | null;
}

export interface PublicProductDetail extends PublicProductRead {
  description: string | null;
  variants: VariantRead[];
  images: ImageRead[];
  brand_id?: string | null;
  brand_name?: string | null;
  category_name?: string | null;
  category_path?: string[];
  published_at?: string | null;
  max_price?: number | null;
  total_stock?: number;
  shop?: PublicShopSummary | null;
}

export interface ListProductsParams {
  category_id?: string;
  search?: string;
  page?: number;
  page_size?: number;
  sort?: 'newest' | 'price_asc' | 'price_desc';
  min_price?: number;
  max_price?: number;
  min_rating?: number;
  min_sold?: number;
  shop_id?: string;
}

// ─── Service functions ───────────────────────────────────────────────────────

/**
 * Lấy danh sách sản phẩm công khai (có phân trang, tìm kiếm, lọc danh mục).
 */
export async function listProducts(
  params?: ListProductsParams,
): Promise<ProductPage> {
  return apiGet<ProductPage>("/products", {
    params: params as Record<string, string | number | undefined>,
  });
}

/**
 * Lấy chi tiết một sản phẩm theo ID.
 */
export async function getProduct(productId: string): Promise<PublicProductDetail> {
  return apiGet<PublicProductDetail>(`/products/${productId}`);
}

/**
 * Lấy danh sách danh mục đang hoạt động.
 */
export async function listCategories(): Promise<CategoryRead[]> {
  return apiGet<CategoryRead[]>("/categories");
}

/**
 * Lấy danh sách thương hiệu.
 */
export async function listBrands(): Promise<BrandRead[]> {
  return apiGet<BrandRead[]>("/brands");
}
