/**
 * useProducts – hook lấy danh sách sản phẩm từ backend.
 * Hỗ trợ tìm kiếm, lọc theo danh mục, phân trang.
 */
import { useEffect, useState } from "react";
import { catalogService, ApiError } from "../lib/api";
import type { ProductPage, PublicProductRead, ListProductsParams } from "../lib/api/services/catalogService";

export const PAGE_SIZE = 9;

export interface UseProductsState {
  products: PublicProductRead[];
  page: ProductPage | null;
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

export function useProducts(params?: ListProductsParams): UseProductsState {
  const [products, setProducts] = useState<PublicProductRead[]>([]);
  const [page, setPage] = useState<ProductPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  // Serialize params để so sánh dependency
  const paramsKey = JSON.stringify(params ?? {});
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    catalogService
      .listProducts(params)
      .then((data: ProductPage) => {
        if (!cancelled) {
          setPage(data);
          setProducts(data.items);
        }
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

  return { products, page, loading, error, refetch: () => setTick((t) => t + 1) };
}
