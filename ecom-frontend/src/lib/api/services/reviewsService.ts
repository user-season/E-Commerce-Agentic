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

export interface PublicReview {
  rating: number;
  comment: string | null;
  created_at: string;
}

export interface ReviewCandidate {
  id: string;
  product_id: string;
  product_name: string;
  sku: string;
  order_number: string;
  shop_name: string;
}

export interface ReviewCandidatePage {
  items: ReviewCandidate[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface PublicReviewPage {
  average_rating: number;
  review_count: number;
  items: PublicReview[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

// ─── Service functions ───────────────────────────────────────────────────────

/** Includes reviews hidden by moderation, visible only to their author. */
export async function listMyReviews(): Promise<ReviewRead[]> {
  return apiGet<ReviewRead[]>("/reviews/me");
}

export async function listReviewCandidates(page = 1, pageSize = 100): Promise<ReviewCandidatePage> {
  return apiGet<ReviewCandidatePage>("/reviews/candidates", {
    params: { page, page_size: pageSize },
  });
}

/**
 * Lấy danh sách đánh giá công khai của một sản phẩm.
 */
export async function listProductReviews(
  productId: string,
  page = 1,
  pageSize = 10,
): Promise<PublicReviewPage> {
  return apiGet<PublicReviewPage>(`/reviews/product/${productId}/summary`, {
    params: { page, page_size: pageSize },
  });
}

/**
 * Gửi đánh giá cho sản phẩm đã mua.
 */
export async function writeReview(payload: ReviewCreate): Promise<ReviewRead> {
  return apiPost<ReviewRead>("/reviews", payload);
}
