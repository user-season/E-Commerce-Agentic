import {
  listMyReviews,
  listReviewCandidates,
  type ReviewCandidate as ReviewCandidateRead,
  type ReviewRead,
} from "../../lib/api/services/reviewsService";
import type { OrderDetail } from "../../lib/api/services/ordersService";

export interface ReviewCandidate {
  id: string;
  productId: string;
  productName: string;
  sku: string;
  orderNumber: string;
  shopName: string;
}

export function deliveredReviewCandidates(orders: OrderDetail[], reviews: ReviewRead[]): ReviewCandidate[] {
  const reviewed = new Set(reviews.map((review) => review.order_item_id));
  return orders.flatMap((detail) => detail.shop_orders
    .filter((part) => part.order.status === "DELIVERED")
    .flatMap((part) => part.items.filter((item) => !reviewed.has(item.id)).map((item) => ({
      id: item.id, productId: item.product_id, productName: item.product_name,
      sku: item.sku_snapshot, orderNumber: detail.order.order_number, shopName: part.shop_name,
    }))));
}

export async function loadCustomerReviews() {
  const [candidatePage, reviews] = await Promise.all([
    listReviewCandidates(),
    listMyReviews(),
  ]);
  const reviewed = new Set(reviews.map((review) => review.order_item_id));
  return {
    reviews,
    candidates: candidatePage.items
      .filter((candidate) => !reviewed.has(candidate.id))
      .map(mapReviewCandidate),
    warning: candidatePage.total > candidatePage.items.length
      ? "Danh sách hiển thị tối đa 100 sản phẩm đã nhận. Vui lòng gửi đánh giá rồi tải lại để xem thêm."
      : null,
  };
}

function mapReviewCandidate(candidate: ReviewCandidateRead): ReviewCandidate {
  return {
    id: candidate.id,
    productId: candidate.product_id,
    productName: candidate.product_name,
    sku: candidate.sku,
    orderNumber: candidate.order_number,
    shopName: candidate.shop_name,
  };
}

export function reviewSummary(reviews: ReviewRead[]) {
  return {
    count: reviews.length,
    rating: reviews.length ? Math.round(reviews.reduce((sum, review) => sum + review.rating, 0) / reviews.length * 10) / 10 : 0,
  };
}
