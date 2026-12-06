import { useEffect, useState } from 'react';
import { getShop } from '../../../lib/api/services/shopService';
import type { ShopRead } from '../../../lib/api/services/sellerService';
import { ApiError } from '../../../lib/api/errors';

/** Resolve a shop directly so links work beyond the provider's cached first page. */
export function usePublicShop(shopId: string | undefined) {
  const [result, setResult] = useState<{ id: string; shop: ShopRead | null; error: string | null } | null>(null);
  const [tick, setTick] = useState(0);
  const [pending, setPending] = useState(true);
  useEffect(() => {
    if (!shopId) return;
    let active = true;
    setPending(true);
    getShop(shopId)
      .then((shop) => { if (active) setResult({ id: shopId, shop, error: null }); })
      .catch((error: unknown) => {
        if (active) setResult({ id: shopId, shop: null, error: error instanceof ApiError && error.status === 404
          ? null : 'Không thể tải thông tin cửa hàng. Vui lòng thử lại.' });
      })
      .finally(() => { if (active) setPending(false); });
    return () => { active = false; };
  }, [shopId, tick]);
  const current = result?.id === shopId ? result : null;
  return {
    shop: current?.shop ?? null,
    loading: Boolean(shopId) && (pending || !current),
    error: current?.error ?? null,
    refetch: () => setTick((value) => value + 1),
  };
}
