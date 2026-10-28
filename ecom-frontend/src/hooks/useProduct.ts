/**
 * useProduct – hook lấy chi tiết một sản phẩm theo ID.
 */
import { useEffect, useState } from "react";
import { catalogService, ApiError } from "../lib/api";
import type { PublicProductDetail } from "../lib/api/services/catalogService";

export interface UseProductState {
  product: PublicProductDetail | null;
  loading: boolean;
  error: string | null;
}

export function useProduct(productId: string | undefined): UseProductState {
  const [product, setProduct] = useState<PublicProductDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!productId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setProduct(null);

    catalogService
      .getProduct(productId)
      .then((data: PublicProductDetail) => {
        if (!cancelled) setProduct(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.message : "Không thể tải sản phẩm",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [productId]);

  return { product, loading, error };
}
