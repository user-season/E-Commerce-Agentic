/**
 * useProductReviews – hook lấy danh sách đánh giá của một sản phẩm.
 */
import { useEffect, useState } from "react";
import { reviewsService, ApiError } from "../lib/api";
import type { ReviewRead } from "../lib/api/services/reviewsService";

export interface UseProductReviewsState {
  reviews: ReviewRead[];
  loading: boolean;
  error: string | null;
}

export function useProductReviews(productId: string | undefined): UseProductReviewsState {
  const [reviews, setReviews] = useState<ReviewRead[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!productId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    reviewsService
      .listProductReviews(productId)
      .then((data: ReviewRead[]) => {
        if (!cancelled) setReviews(data);
      })
      .catch((err: unknown) => {
        if (!cancelled)
          setError(
            err instanceof ApiError ? err.message : "Không thể tải đánh giá",
          );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [productId]);

  return { reviews, loading, error };
}
