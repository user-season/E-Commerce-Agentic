import { apiGet } from '../client';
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

export function getCustomerRecommendations(): Promise<CustomerRecommendations> {
  return apiGet<CustomerRecommendations>('/recommendations/customer/me', {
    params: { limit: 8 },
  });
}
