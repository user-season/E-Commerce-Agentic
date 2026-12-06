/**
 * NAOH catalog types and utilities.
 * Dữ liệu mock đã được loại bỏ hoàn toàn; toàn bộ catalog được tải từ cơ sở dữ liệu qua backend API.
 */
export type Variant = { id: string; label: string; priceDelta: number; stock: number };
export type Product = {
  id: number | string;
  slug: string;
  name: string;
  category: string;
  brand: string;
  image: string;
  gallery: string[];
  video?: string;
  price: number;
  originalPrice?: number;
  rating: number;
  reviews: number;
  tag?: string;
  createdAt: string;
  sellerId: string;
  description: string;
  highlights: string[];
  specifications: { label: string; value: string }[];
  variants: Variant[];
  /** Product loaded from a listing summary; variants must be fetched on the detail page. */
  summaryOnly?: boolean;
};
export type Category = { id: string; name: string; image: string };

// Toàn bộ dữ liệu được tải từ DB qua backend API, mặc định rỗng nếu chưa có dữ liệu trong DB
export const categories: Category[] = [];
export const sellers: { id: string; name: string; rating: number; response: string }[] = [];
export const products: Product[] = [];

export const productById = (id: number | string) => products.find(p => String(p.id) === String(id));
export const defaultVariant = (p: Product) => p.variants.find(v => v.stock > 0);
export const finalPrice = (p: Product, variantId: string) => p.price + (p.variants.find(v => v.id === variantId)?.priceDelta ?? 0);
export const vnd = (value: number) => new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND', maximumFractionDigits: 0 }).format(value);
