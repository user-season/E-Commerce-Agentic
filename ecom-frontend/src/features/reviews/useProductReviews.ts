import { useEffect, useState } from "react";
import { listProductReviews, type PublicReview } from "../../lib/api/services/reviewsService";

export function useProductReviews(productId: string | undefined) {
  const [state, setState] = useState<{
    productId?: string;
    reviews: PublicReview[];
    count: number;
    rating: number;
    ratingBreakdown: Record<string, number>;
    totalPages: number;
    loading: boolean;
    error: string | null;
  }>({
    reviews: [],
    count: 0,
    rating: 0,
    ratingBreakdown: {},
    totalPages: 0,
    loading: true,
    error: null,
  });
  const [pagination, setPagination] = useState({ productId, page: 1 });
  const page = pagination.productId === productId ? pagination.page : 1;
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    setPagination({ productId, page: 1 });
  }, [productId]);
  useEffect(() => {
    let ignore = false;
    setState({
      productId,
      reviews: [],
      count: 0,
      rating: 0,
      ratingBreakdown: {},
      totalPages: 0,
      loading: true,
      error: null,
    });
    if (!productId) return () => { ignore = true; };
    listProductReviews(productId, page).then((result) => {
      if (!ignore) setState({
        productId,
        reviews: result.items,
        count: result.review_count,
        rating: result.average_rating,
        ratingBreakdown: result.rating_breakdown ?? {},
        totalPages: result.total_pages,
        loading: false,
        error: null,
      });
    }).catch(() => {
      if (!ignore) setState({
        productId,
        reviews: [],
        count: 0,
        rating: 0,
        ratingBreakdown: {},
        totalPages: 0,
        loading: false,
        error: "Không thể tải đánh giá sản phẩm.",
      });
    });
    return () => { ignore = true; };
  }, [productId, page, revision]);
  const current = state.productId === productId
    ? state
    : { ...state, reviews: [], count: 0, rating: 0, ratingBreakdown: {}, totalPages: 0, loading: true, error: null };
  return {
    ...current,
    page,
    setPage: (nextPage: number) => setPagination({ productId, page: Math.max(1, nextPage) }),
    refetch: () => setRevision((value) => value + 1),
  };
}
