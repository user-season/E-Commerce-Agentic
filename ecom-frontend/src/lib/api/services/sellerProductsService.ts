import { apiDelete, apiGet, apiPatch, apiPost } from "../client";
import { ApiError } from "../errors";
import type { ImageRead } from "./catalogService";

export interface SellerProduct {
  id: string;
  shop_id: string;
  category_id: string;
  brand_id: string | null;
  name: string;
  slug: string;
  description: string | null;
  status: string;
}
export interface SellerVariant {
  id: string;
  product_id: string;
  sku: string;
  price: string | number;
  attributes: Record<string, string>;
  is_active: boolean;
  available_quantity: number;
  quantity_on_hand: number;
  quantity_reserved: number;
}
export interface SellerProductDetail extends SellerProduct {
  variants: SellerVariant[];
  images: ImageRead[];
  rejection_reason: string | null;
}
export interface CreateSellerProduct {
  shop_id: string;
  category_id: string;
  brand_id: string | null;
  name: string;
  slug: string;
  description: string | null;
}
export interface CreateSellerVariant {
  sku: string;
  price: string;
  stock: number;
  attributes: Record<string, string>;
}
export interface SellerStock {
  variant_id: string;
  quantity_on_hand: number;
  quantity_reserved: number;
}

export interface UpdateSellerVariant {
  price?: string;
  attributes?: Record<string, string>;
  is_active?: boolean;
}

export const editableProduct = (product: SellerProduct) =>
  product.status === "draft" ||
  product.status === "rejected" ||
  product.status === "approved";

export const submittableProduct = (product: SellerProduct) =>
  product.status === "draft" || product.status === "rejected";

export const listSellerProducts = (shopId: string) =>
  apiGet<SellerProduct[]>(`/seller/shops/${shopId}/products`);
export const getSellerProduct = (productId: string) =>
  apiGet<SellerProductDetail>(`/seller/products/${productId}`);
export const getSellerStock = (variantId: string) =>
  apiGet<SellerStock>(`/seller/inventory/${variantId}`);

/** A successful write must not be described as a failed write if only its refresh failed. */
export class SavedButRefreshFailed extends Error {
  constructor(public readonly productId: string) {
    super("Máy chủ đã lưu thay đổi, nhưng chưa tải lại được dữ liệu. Hãy tải lại; không gửi thao tác lần nữa.");
  }
}
async function refreshSaved(productId: string): Promise<SellerProductDetail> {
  try {
    return await getSellerProduct(productId);
  } catch {
    throw new SavedButRefreshFailed(productId);
  }
}

/** Metadata is deliberately saved first. Its UUID is the durable recovery point for child writes. */
export async function createSellerDraft(input: CreateSellerProduct): Promise<SellerProduct> {
  const payload = { ...input, name: input.name.trim(), slug: input.slug.trim() };
  if (payload.name.length < 3 || payload.name.length > 255 || !payload.shop_id || !payload.category_id ||
      !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(payload.slug) || payload.slug.length > 300) {
    throw new Error("Tên cần 3–255 ký tự, danh mục và đường dẫn chữ thường/số nối bằng dấu gạch ngang là bắt buộc.");
  }
  try {
    return await apiPost<SellerProduct>("/seller/products", payload);
  } catch (error) {
    // A transport/5xx error may happen AFTER commit. Reconcile by the shop-unique slug,
    // but never silently adopt an existing product after a definite 4xx rejection.
    if (!(error instanceof ApiError) || error.status >= 500) {
      try {
        const existing = (await listSellerProducts(payload.shop_id)).find((item) =>
          item.slug === payload.slug && item.name === payload.name && item.category_id === payload.category_id);
        if (existing) return existing;
      } catch { /* Keep the original failure; never replay the POST automatically. */ }
    }
    throw error;
  }
}

export async function saveSellerMetadata(product: SellerProduct, name: string, description: string) {
  if (!editableProduct(product)) throw new Error("Sản phẩm đang chờ duyệt nên tạm khóa chỉnh sửa.");
  if (name.trim().length < 3 || name.trim().length > 255) throw new Error("Tên cần 3–255 ký tự.");
  await apiPatch<SellerProduct>(`/seller/products/${product.id}`, { name: name.trim(), description });
  return refreshSaved(product.id);
}

export function parseVariantInput(sku: string, price: string, stock: string, attributesJson: string): CreateSellerVariant {
  if (!sku.trim() || sku.trim().length > 100) throw new Error("SKU cần 1–100 ký tự.");
  if (!/^\d{1,16}(?:\.\d{1,2})?$/.test(price.trim())) throw new Error("Giá phải không âm, tối đa 16 chữ số nguyên và 2 chữ số thập phân.");
  if (!/^\d+$/.test(stock) || !Number.isSafeInteger(Number(stock))) throw new Error("Tồn đầu phải là số nguyên không âm an toàn.");
  let attributes: unknown;
  try { attributes = JSON.parse(attributesJson); } catch { throw new Error('Thuộc tính phải là JSON, ví dụ {"Màu":"Đỏ","Size":"M"}.'); }
  if (!attributes || Array.isArray(attributes) || typeof attributes !== "object" ||
      Object.entries(attributes).some(([key, value]) => !key.trim() || typeof value !== "string")) {
    throw new Error("Thuộc tính phải là object có khóa và giá trị chuỗi.");
  }
  return { sku: sku.trim(), price: price.trim(), stock: Number(stock), attributes: attributes as Record<string, string> };
}

export function parseVariantUpdateInput(
  price: string,
  attributesJson: string,
  isActive: boolean,
): UpdateSellerVariant {
  if (!/^\d{1,16}(?:\.\d{1,2})?$/.test(price.trim())) {
    throw new Error("Giá phải không âm, tối đa 16 chữ số nguyên và 2 chữ số thập phân.");
  }
  let attributes: unknown;
  try {
    attributes = JSON.parse(attributesJson);
  } catch {
    throw new Error('Thuộc tính phải là JSON, ví dụ {"Màu":"Đỏ","Size":"M"}.');
  }
  if (
    !attributes ||
    Array.isArray(attributes) ||
    typeof attributes !== "object" ||
    Object.entries(attributes).some(
      ([key, value]) => !key.trim() || typeof value !== "string",
    )
  ) {
    throw new Error("Thuộc tính phải là object có khóa và giá trị chuỗi.");
  }
  return {
    price: price.trim(),
    attributes: attributes as Record<string, string>,
    is_active: isActive,
  };
}

export async function addSellerVariant(product: SellerProductDetail, input: CreateSellerVariant) {
  if (!editableProduct(product)) throw new Error("SKU tạm khóa trong khi chờ duyệt.");
  if (product.variants.some((variant) => variant.sku === input.sku)) throw new Error("SKU đã tồn tại. Hãy tải lại trước khi thử lại.");
  // Validate again at the service boundary, preserving Decimal as a string.
  const payload = parseVariantInput(input.sku, input.price, String(input.stock), JSON.stringify(input.attributes));
  await apiPost<SellerVariant>(`/seller/products/${product.id}/variants`, payload);
  return refreshSaved(product.id);
}

export async function updateSellerVariant(
  product: SellerProductDetail,
  variantId: string,
  input: UpdateSellerVariant,
) {
  if (!editableProduct(product)) throw new Error("SKU tạm khóa trong khi chờ duyệt.");
  await apiPatch<SellerVariant>(
    `/seller/products/${product.id}/variants/${variantId}`,
    input,
  );
  return refreshSaved(product.id);
}

export async function addSellerImage(product: SellerProductDetail, rawUrl: string) {
  if (!editableProduct(product)) throw new Error("Ảnh tạm khóa trong khi chờ duyệt.");
  let url: URL;
  try { url = new URL(rawUrl.trim()); } catch { throw new Error("Hãy nhập URL ảnh HTTP(S) hợp lệ."); }
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) throw new Error("Chỉ hỗ trợ URL ảnh HTTP(S), không chứa thông tin đăng nhập.");
  if (product.images.some((image) => image.url === url.href)) throw new Error("URL ảnh này đã được lưu.");
  const sortOrder = product.images.reduce((next, image) => Math.max(next, image.sort_order + 1), 0);
  await apiPost<ImageRead>(`/seller/products/${product.id}/images`, { url: url.href, sort_order: sortOrder, variant_id: null });
  return refreshSaved(product.id);
}

export async function deleteSellerImage(product: SellerProductDetail, imageId: string) {
  if (!editableProduct(product)) throw new Error("Ảnh tạm khóa trong khi chờ duyệt.");
  await apiDelete(`/seller/products/${product.id}/images/${imageId}`);
  return refreshSaved(product.id);
}

export async function submitSellerProduct(product: SellerProductDetail) {
  if (!submittableProduct(product)) throw new Error("Sản phẩm không ở trạng thái có thể gửi duyệt.");
  if (!product.variants.length) throw new Error("Cần tạo ít nhất một SKU trước khi gửi duyệt.");
  await apiPost<SellerProduct>(`/seller/products/${product.id}/submit`);
  return refreshSaved(product.id);
}

export async function adjustSellerStock(variantId: string, delta: number, reason: string) {
  if (!Number.isInteger(delta) || delta === 0 || Math.abs(delta) > 1_000_000 ||
      reason.trim().length < 3 || reason.trim().length > 200) {
    throw new Error("Điều chỉnh là số nguyên khác 0 trong ±1.000.000; lý do cần 3–200 ký tự.");
  }
  // No automatic retry: a lost response can mean the stock was already adjusted.
  return apiPost<SellerStock>(`/seller/inventory/${variantId}/adjust`, { delta, reason: reason.trim() });
}
