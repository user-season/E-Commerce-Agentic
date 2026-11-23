import { useEffect, useState } from "react";
import { reviewsService, ApiError } from "../lib/api";
import type { PublicReview, PublicReviewPage } from "../lib/api/services/reviewsService";

export interface UseProductReviewsState {
  reviews: PublicReview[];
  summary: Omit<PublicReviewPage, "items"> | null;
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

export function useProductReviews(productId: string | undefined): UseProductReviewsState {
  const [state, setState] = useState<{
    productId?: string; reviews: PublicReview[]; summary: Omit<PublicReviewPage, "items"> | null; loading: boolean; error: string | null;
  }>({ reviews: [], summary: null, loading: true, error: null });
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let cancelled = false;
    if (!productId) return;
    setState({ productId, reviews: [], summary: null, loading: true, error: null });
    reviewsService.listProductReviews(productId).then((result) => {
      if (!cancelled) setState({
        productId, reviews: result.items,
        summary: { average_rating: result.average_rating, review_count: result.review_count,
          page: result.page, page_size: result.page_size, total: result.total, total_pages: result.total_pages },
        loading: false, error: null,
      });
    }).catch((cause: unknown) => {
      if (!cancelled) setState({ productId, reviews: [], summary: null, loading: false,
        error: cause instanceof ApiError ? cause.message : "Không thể tải đánh giá." });
    });
    return () => { cancelled = true; };
  }, [productId, revision]);
  // Never show the previous product's rating during route changes.
  const current = state.productId === productId ? state : { reviews: [], summary: null, loading: true, error: null };
  return { ...current, refetch: () => setRevision((value) => value + 1) };
}
