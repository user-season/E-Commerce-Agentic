import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  getCustomerRecommendations,
  getItemRecommendations,
  getProductRecommendations,
} from '../src/lib/api/services/recommendationService';
import {
  activateRecommendationModel,
  getActiveRecommendationDeployment,
  listDatasetExtractions,
  listRecommendationModels,
  listTrainingJobs,
} from '../src/lib/api/services/adminService';

const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status,
  headers: { 'Content-Type': 'application/json' },
});

afterEach(() => vi.unstubAllGlobals());

describe('customer recommendation API', () => {
  it('requests up to eight personalized products from the authenticated backend route', async () => {
    const payload = { model_version: 'v1', strategy: 'hybrid', items: [] };
    const fetch = vi.fn().mockResolvedValue(response(payload));
    vi.stubGlobal('fetch', fetch);

    await expect(getCustomerRecommendations()).resolves.toEqual(payload);

    const [url, options] = fetch.mock.calls[0];
    expect(new URL(String(url)).pathname).toBe('/api/v1/recommendations/customer/me');
    expect(new URL(String(url)).searchParams.get('limit')).toBe('8');
    expect(options.credentials).toBe('include');
  });

  it('requests PDP and cart item-to-item recommendations', async () => {
    const payload = { model_version: 'v1', strategy: 'hybrid', items: [] };
    const fetch = vi.fn()
      .mockResolvedValueOnce(response(payload))
      .mockResolvedValueOnce(response(payload));
    vi.stubGlobal('fetch', fetch);

    await expect(getProductRecommendations('prod-1', 4)).resolves.toEqual(payload);
    await expect(getItemRecommendations(['prod-1'], ['prod-1'], 4)).resolves.toEqual(payload);

    expect(new URL(String(fetch.mock.calls[0][0])).pathname).toBe('/api/v1/recommendations/products/prod-1');
    const [itemsUrl, itemsOptions] = fetch.mock.calls[1];
    expect(new URL(String(itemsUrl)).pathname).toBe('/api/v1/recommendations/items');
    expect(itemsOptions.method).toBe('POST');
    expect(JSON.parse(String(itemsOptions.body))).toEqual({
      seed_product_ids: ['prod-1'],
      exclude_product_ids: ['prod-1'],
      limit: 4,
    });
  });
});

describe('admin recommendation API', () => {
  it('passes limit query param for extraction and training job lists', async () => {
    const fetch = vi.fn()
      .mockResolvedValueOnce(response([]))
      .mockResolvedValueOnce(response([]));
    vi.stubGlobal('fetch', fetch);

    await listDatasetExtractions(25);
    await listTrainingJobs(30);

    expect(new URL(String(fetch.mock.calls[0][0])).searchParams.get('limit')).toBe('25');
    expect(new URL(String(fetch.mock.calls[1][0])).searchParams.get('limit')).toBe('30');
  });

  it('lists models, handles missing active deployment as null, and activates model via PUT', async () => {
    const model = {
      model_version: 'rec-v1',
      dataset_id: '10000000-0000-0000-0000-000000000001',
      computed_at: '2026-11-24T00:00:00Z',
      artifact_schema_version: 1,
      evaluation_status: 'evaluated',
    };
    const deployment = {
      model_version: 'rec-v1',
      previous_model_version: null,
      activated_at: '2026-11-24T00:01:00Z',
      evaluation_status: 'evaluated',
    };
    const fetch = vi.fn()
      .mockResolvedValueOnce(response([model]))
      .mockResolvedValueOnce(response({ detail: { code: 'active_model_not_found' } }, 404))
      .mockResolvedValueOnce(response(deployment));
    vi.stubGlobal('fetch', fetch);

    await expect(listRecommendationModels()).resolves.toEqual([model]);
    await expect(getActiveRecommendationDeployment()).resolves.toBeNull();
    await expect(activateRecommendationModel('rec-v1')).resolves.toEqual(deployment);

    const [putUrl, putOptions] = fetch.mock.calls[2];
    expect(new URL(String(putUrl)).pathname).toBe('/api/v1/admin/recommendation/deployments/active');
    expect(putOptions.method).toBe('PUT');
    expect(JSON.parse(String(putOptions.body))).toEqual({ model_version: 'rec-v1' });
  });
});
