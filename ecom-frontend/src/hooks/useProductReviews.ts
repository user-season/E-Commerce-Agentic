import { useEffect, useState } from "react";
import { reviewsService, ApiError } from "../lib/api";
import type { ReviewRead } from "../lib/api/services/reviewsService";

export interface UseProductReviewsState {
  reviews: ReviewRead[];
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

export function useProductReviews(productId: string | undefined): UseProductReviewsState {
  const [state, setState] = useState<{
    productId?: string; reviews: ReviewRead[]; loading: boolean; error: string | null;
  }>({ reviews: [], loading: true, error: null });
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let cancelled = false;
    if (!productId) return;
    setState({ productId, reviews: [], loading: true, error: null });
    reviewsService.listProductReviews(productId).then((reviews) => {
      if (!cancelled) setState({ productId, reviews, loading: false, error: null });
    }).catch((cause: unknown) => {
      if (!cancelled) setState({ productId, reviews: [], loading: false,
        error: cause instanceof ApiError ? cause.message : "Không thể tải đánh giá." });
    });
    return () => { cancelled = true; };
  }, [productId, revision]);
  // Never show the previous product's rating during route changes.
  const current = state.productId === productId ? state : { reviews: [], loading: true, error: null };
  return { ...current, refetch: () => setRevision((value) => value + 1) };
}
