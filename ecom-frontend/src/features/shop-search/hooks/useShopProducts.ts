import { useProducts } from '../../../hooks/useProducts';

export function useShopProducts(shopId: string | undefined, page: number, pageSize = 9) {
  const result = useProducts({ shop_id: shopId, page, page_size: pageSize });
  return {
    ...result,
    total: result.page?.total ?? 0,
    totalPages: result.page?.total_pages ?? 0,
  };
}
