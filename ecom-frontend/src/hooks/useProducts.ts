/**
 * useProducts – hook lấy danh sách sản phẩm từ backend.
 * Hỗ trợ tìm kiếm, lọc theo danh mục, phân trang.
 */
import { useEffect, useRef, useState } from "react";
import { catalogService, ApiError } from "../lib/api";
import type { PublicProductRead, ListProductsParams } from "../lib/api/services/catalogService";

export interface UseProductsState {
  products: PublicProductRead[];
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

export function useProducts(params?: ListProductsParams): UseProductsState {
  const [products, setProducts] = useState<PublicProductRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  // Serialize params để so sánh dependency
  const paramsKey = JSON.stringify(params ?? {});
  const paramsRef = useRef(paramsKey);
  paramsRef.current = paramsKey;

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    catalogService
      .listProducts(params)
      .then((data: PublicProductRead[]) => {
        if (!cancelled) setProducts(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Không thể tải sản phẩm");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [paramsKey, tick]);

  return { products, loading, error, refetch: () => setTick((t) => t + 1) };
}
