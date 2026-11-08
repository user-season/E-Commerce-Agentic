import { ordersService } from "../../lib/api";
import { listMyReviews, type ReviewRead } from "../../lib/api/services/reviewsService";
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
  const [summaries, reviews] = await Promise.all([ordersService.listOrders(), listMyReviews()]);
  // Summary items deliberately do not contain order_item UUIDs or each shop-order's status.
  const details = await Promise.allSettled(summaries.map((order) => ordersService.getOrder(order.id)));
  const orders = details.flatMap((result) => result.status === "fulfilled" ? [result.value] : []);
  return {
    reviews, candidates: deliveredReviewCandidates(orders, reviews),
    warning: details.some((result) => result.status === "rejected")
      ? "Một số đơn chưa tải được. Danh sách có thể chưa đầy đủ; vui lòng thử tải lại." : null,
  };
}

export function reviewSummary(reviews: ReviewRead[]) {
  return {
    count: reviews.length,
    rating: reviews.length ? Math.round(reviews.reduce((sum, review) => sum + review.rating, 0) / reviews.length * 10) / 10 : 0,
  };
}
