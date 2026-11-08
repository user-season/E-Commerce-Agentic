/**
 * Reviews service – đọc và viết đánh giá sản phẩm.
 * Tương ứng backend:
 *   GET  /reviews/product/:id
 *   POST /reviews
 */
import { apiGet, apiPost } from "../client";

// ─── Types khớp với backend schemas ─────────────────────────────────────────

export interface ReviewCreate {
  order_item_id: string;
  rating: number;
  comment?: string;
}

export interface ReviewRead {
  id: string;
  product_id: string;
  user_id: string;
  order_item_id: string;
  rating: number;
  comment: string | null;
}

// ─── Service functions ───────────────────────────────────────────────────────

/** Includes reviews hidden by moderation, visible only to their author. */
export async function listMyReviews(): Promise<ReviewRead[]> {
  return apiGet<ReviewRead[]>("/reviews/me");
}

/**
 * Lấy danh sách đánh giá công khai của một sản phẩm.
 */
export async function listProductReviews(productId: string): Promise<ReviewRead[]> {
  return apiGet<ReviewRead[]>(`/reviews/product/${productId}`);
}

/**
 * Gửi đánh giá cho sản phẩm đã mua.
 */
export async function writeReview(payload: ReviewCreate): Promise<ReviewRead> {
  return apiPost<ReviewRead>("/reviews", payload);
}
