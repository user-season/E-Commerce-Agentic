/**
 * Reviews service – đọc, viết đánh giá sản phẩm và quản lý phản hồi người bán.
 * Tương ứng backend:
 *   GET  /reviews/me
 *   GET  /reviews/candidates
 *   GET  /reviews/product/:id/summary
 *   POST /reviews
 *   GET  /seller/shops/:shopId/reviews
 *   POST /seller/shops/:shopId/reviews/:reviewId/reply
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
  user_id?: string;
  order_item_id: string;
  rating: number;
  comment: string | null;
  status?: string;
  seller_reply?: string | null;
  seller_replied_at?: string | null;
  created_at?: string | null;
  product_name?: string | null;
  sku?: string | null;
  order_number?: string | null;
}

export interface PublicReview {
  id?: string;
  rating: number;
  comment: string | null;
  created_at: string;
  seller_reply?: string | null;
  seller_replied_at?: string | null;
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
  rating_breakdown?: Record<string, number>;
  items: PublicReview[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface SellerReviewRead {
  id: string;
  product_id: string;
  product_name: string;
  product_slug: string;
  order_item_id: string;
  order_number: string;
  sku_snapshot: string;
  author_name: string;
  rating: number;
  comment: string | null;
  status: string;
  seller_reply: string | null;
  seller_replied_at: string | null;
  created_at: string;
}

export interface SellerReviewPage {
  items: SellerReviewRead[];
  average_rating: number;
  total_reviews: number;
  unreplied_count: number;
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface SellerReviewQuery {
  page?: number;
  page_size?: number;
  rating?: number;
  replied?: boolean;
  product_id?: string;
  search?: string;
}

// ─── Service functions ───────────────────────────────────────────────────────

/** Includes reviews hidden by moderation, visible only to their author. */
export async function listMyReviews(productId?: string): Promise<ReviewRead[]> {
  return apiGet<ReviewRead[]>(
    "/reviews/me",
    productId ? { params: { product_id: productId } } : undefined,
  );
}

export async function listReviewCandidates(
  page = 1,
  pageSize = 100,
  productId?: string,
): Promise<ReviewCandidatePage> {
  return apiGet<ReviewCandidatePage>("/reviews/candidates", {
    params: {
      page,
      page_size: pageSize,
      ...(productId ? { product_id: productId } : {}),
    },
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

/**
 * Lấy danh sách đánh giá của gian hàng cho người bán.
 */
export async function listSellerReviews(
  shopId: string,
  query: SellerReviewQuery = {},
): Promise<SellerReviewPage> {
  const params: Record<string, string | number | boolean> = {
    page: query.page ?? 1,
    page_size: query.page_size ?? 10,
  };
  if (query.rating !== undefined) params.rating = query.rating;
  if (query.replied !== undefined) params.replied = query.replied;
  if (query.product_id) params.product_id = query.product_id;
  if (query.search?.trim()) params.search = query.search.trim();
  return apiGet<SellerReviewPage>(`/seller/shops/${shopId}/reviews`, { params });
}

/**
 * Gửi hoặc cập nhật phản hồi của gian hàng đối với một đánh giá khách hàng.
 */
export async function replySellerReview(
  shopId: string,
  reviewId: string,
  reply: string,
): Promise<SellerReviewRead> {
  return apiPost<SellerReviewRead>(
    `/seller/shops/${shopId}/reviews/${reviewId}/reply`,
    { reply },
  );
}
