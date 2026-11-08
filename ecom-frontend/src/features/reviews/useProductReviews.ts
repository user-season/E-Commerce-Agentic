import { useEffect, useState } from "react";
import { listProductReviews, type ReviewRead } from "../../lib/api/services/reviewsService";
import { reviewSummary } from "./reviewData";

export function useProductReviews(productId: string | undefined) {
  const [state, setState] = useState<{ productId?: string; reviews: ReviewRead[]; loading: boolean; error: string | null }>({ reviews: [], loading: true, error: null });
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let ignore = false;
    setState({ productId, reviews: [], loading: true, error: null });
    if (!productId) return () => { ignore = true; };
    listProductReviews(productId).then((reviews) => {
      if (!ignore) setState({ productId, reviews, loading: false, error: null });
    }).catch(() => {
      if (!ignore) setState({ productId, reviews: [], loading: false, error: "Không thể tải đánh giá sản phẩm." });
    });
    return () => { ignore = true; };
  }, [productId, revision]);
  // Never show the previous product's ratings during a route change.
  const current = state.productId === productId ? state : { reviews: [], loading: true, error: null };
  return { ...current, ...reviewSummary(current.reviews), refetch: () => setRevision((value) => value + 1) };
}
