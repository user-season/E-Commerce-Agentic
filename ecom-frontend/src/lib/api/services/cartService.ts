/**
 * Cart service – xem giỏ hàng, thêm / cập nhật / xóa item.
 * Tương ứng backend:
 *   GET    /cart
 *   POST   /cart/items
 *   PATCH  /cart/items/:id
 *   DELETE /cart/items/:id
 */
import { apiDelete, apiGet, apiPatch, apiPost } from "../client";
import { normalizeMoney, type MoneyInput } from '../../money';

// ─── Types khớp với backend schemas ─────────────────────────────────────────

export interface CartLine {
  id: string;
  variant_id: string;
  quantity: number;
  unit_price: number;
  subtotal: number;
  product_id: string;
  product_slug: string;
  product_name: string;
  shop_id: string;
  shop_name: string;
  sku: string;
  attributes: Record<string, string>;
  available_quantity: number;
  image_url: string | null;
}

export interface CartRead {
  items: CartLine[];
  total: number;
}

export interface AddCartItemRequest {
  variant_id: string;
  quantity: number;
}

export interface UpdateCartItemRequest {
  quantity: number;
}

export interface CartItemMutationResponse {
  id: string;
  quantity: number;
}

// ─── Service functions ───────────────────────────────────────────────────────

/**
 * Lấy giỏ hàng của user đang đăng nhập.
 */
export type CartReadResponse = Omit<CartRead, 'items' | 'total'> & {
  items: Array<Omit<CartLine, 'unit_price' | 'subtotal'> & { unit_price: MoneyInput; subtotal: MoneyInput }>;
  total: MoneyInput;
};

export function normalizeCart(data: CartReadResponse): CartRead {
  return {
    ...data,
    items: data.items.map((line) => ({ ...line, unit_price: normalizeMoney(line.unit_price), subtotal: normalizeMoney(line.subtotal) })),
    total: normalizeMoney(data.total),
  };
}

export async function getCart(): Promise<CartRead> {
  return normalizeCart(await apiGet<CartReadResponse>("/cart"));
}

/**
 * Thêm item vào giỏ hàng.
 */
export async function addCartItem(
  payload: AddCartItemRequest,
): Promise<CartItemMutationResponse> {
  return apiPost<CartItemMutationResponse>("/cart/items", payload);
}

/**
 * Cập nhật số lượng một item trong giỏ.
 */
export async function updateCartItem(
  itemId: string,
  payload: UpdateCartItemRequest,
): Promise<CartItemMutationResponse> {
  return apiPatch<CartItemMutationResponse>(`/cart/items/${itemId}`, payload);
}

/**
 * Xóa một item khỏi giỏ hàng.
 */
export async function deleteCartItem(itemId: string): Promise<void> {
  return apiDelete(`/cart/items/${itemId}`);
}
