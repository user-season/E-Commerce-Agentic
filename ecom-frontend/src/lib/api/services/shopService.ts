import { apiGet } from '../client';
import type { ShopRead } from './sellerService';

export interface ShopPage {
  items: ShopRead[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface SearchShopsParams {
  search?: string;
  page?: number;
  page_size?: number;
}

/** Search all active shops on the server, not the provider's first cached page. */
export function searchShops(params: SearchShopsParams): Promise<ShopPage> {
  return apiGet<ShopPage>('/shops/search', { params: { ...params } });
}

export function getShop(shopId: string): Promise<ShopRead> {
  return apiGet<ShopRead>(`/shops/${shopId}`);
}
