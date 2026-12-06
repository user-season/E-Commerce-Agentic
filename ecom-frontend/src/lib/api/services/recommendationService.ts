import { apiGet, apiPost } from '../client';
import type { PublicProductRead } from './catalogService';

export interface RecommendationItem {
  product_id: string;
  score: number;
  reasons: string[];
  product: PublicProductRead;
}

export interface CustomerRecommendations {
  model_version: string | null;
  strategy: string;
  items: RecommendationItem[];
}

export function getCustomerRecommendations(limit = 8): Promise<CustomerRecommendations> {
  return apiGet<CustomerRecommendations>('/recommendations/customer/me', {
    params: { limit },
  });
}

export function getProductRecommendations(productId: string, limit = 4): Promise<CustomerRecommendations> {
  return apiGet<CustomerRecommendations>(`/recommendations/products/${encodeURIComponent(productId)}`, {
    params: { limit },
  });
}

export function getItemRecommendations(
  seedProductIds: string[],
  excludeProductIds: string[] = [],
  limit = 4,
): Promise<CustomerRecommendations> {
  return apiPost<CustomerRecommendations>('/recommendations/items', {
    seed_product_ids: seedProductIds,
    exclude_product_ids: excludeProductIds,
    limit,
  });
}
