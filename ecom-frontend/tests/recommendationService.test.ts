import { afterEach, describe, expect, it, vi } from 'vitest';
import { getCustomerRecommendations } from '../src/lib/api/services/recommendationService';

const response = (body: unknown) => new Response(JSON.stringify(body), {
  status: 200,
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
});
