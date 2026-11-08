import { useEffect, useState } from 'react';
import { searchShops, type ShopPage } from '../../../lib/api/services/shopService';

export function useShopSearch(query: string, page = 1, pageSize = 20, enabled = true) {
  const term = query.trim();
  const key = JSON.stringify([term, page, pageSize]);
  const [result, setResult] = useState<{ key: string; data: ShopPage | null; error: string | null } | null>(null);
  const [tick, setTick] = useState(0);
  const [pending, setPending] = useState(true);

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    setPending(true);
    searchShops({ search: term || undefined, page, page_size: pageSize })
      .then((data) => { if (active) setResult({ key, data, error: null }); })
      .catch(() => {
        if (active) setResult({ key, data: null, error: 'Không thể tải cửa hàng. Vui lòng thử lại.' });
      })
      .finally(() => { if (active) setPending(false); });
    return () => { active = false; };
  }, [term, page, pageSize, key, tick, enabled]);

  const current = enabled && result?.key === key ? result : null;
  return {
    data: current?.data ?? null,
    error: current?.error ?? null,
    loading: enabled && (pending || !current),
    refetch: () => setTick((value) => value + 1),
  };
}
