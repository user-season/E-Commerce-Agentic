import { afterEach, describe, expect, it, vi } from 'vitest';
import { getAdminUser, getAdminShop, getAdminProduct, getAdminApplication } from '../src/lib/api/services/adminDetailService';
afterEach(() => vi.unstubAllGlobals());
describe('admin detail HTTP contract', () => {
  it.each([
    ['users', getAdminUser], ['shops', getAdminShop], ['products', getAdminProduct], ['seller-applications', getAdminApplication],
  ] as const)('loads %s through admin-only endpoint', async (resource, load) => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: 'record' }), { status: 200 }));
    vi.stubGlobal('fetch', fetch);
    expect(await load('record')).toEqual({ id: 'record' });
    expect(new URL(String(fetch.mock.calls[0][0])).pathname).toBe(`/api/v1/admin/${resource}/record`);
    expect(fetch.mock.calls[0][1].method).toBe('GET');
  });
  it('propagates forbidden responses instead of returning empty details', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Forbidden' }), { status: 403 })));
    await expect(getAdminProduct('record')).rejects.toMatchObject({ status: 403 });
  });
});
