import { useEffect, useState } from 'react';
import { ApiError, catalogService } from '../../../lib/api';
import type { PublicProductDetail } from '../../../lib/api/services/catalogService';

export function useProductDetail(productId: string | undefined) {
  const [product, setProduct] = useState<PublicProductDetail | null>(null);
  const [loading, setLoading] = useState(Boolean(productId));
  const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let active = true;
    if (!productId) {
      setProduct(null);
      setLoading(false);
      setError('Không tìm thấy sản phẩm.');
      return () => { active = false; };
    }
    setLoading(true);
    setError(null);
    catalogService.getProduct(productId)
      .then((result) => { if (active) setProduct(result); })
      .catch((cause: unknown) => {
        if (active) {
          setProduct(null);
          setError(cause instanceof ApiError ? cause.message : 'Không thể tải sản phẩm.');
        }
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [productId, retry]);

  return { product, loading, error, refetch: () => setRetry((value) => value + 1) };
}
