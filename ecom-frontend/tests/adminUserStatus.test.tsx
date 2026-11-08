import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { ReactElement } from 'react';
import type { AdminUserRead } from '../src/lib/api/services/adminService';

const seam = vi.hoisted(() => ({
  users: [] as AdminUserRead[],
  notify: vi.fn(),
  listUsers: vi.fn(),
  stateIndex: 0,
}));
vi.mock('react', () => ({
  useState: () => [
    [seam.users, false, ''][seam.stateIndex++],
    vi.fn(),
  ],
  useEffect: vi.fn(),
}));
vi.mock('../src/app/providers/ShopProvider', () => ({
  useShop: () => ({ notify: seam.notify }),
}));
vi.mock('../src/features/marketplace/components/WorkspaceLayout', () => ({
  PageHeading: () => null,
  Pill: () => null,
}));
// Keep the actual service and HTTP client so assertions cover the serialized body.
vi.mock('../src/lib/api', async () => {
  const service = await import('../src/lib/api/services/adminService');
  return { adminService: { ...service, listUsers: seam.listUsers } };
});
import { AdminCustomersPage } from '../src/pages/admin/AdminPeoplePages';

type TestElement = ReactElement<{ children?: unknown; onClick?: () => Promise<void> }>;
function findButton(node: unknown): TestElement | undefined {
  if (Array.isArray(node)) {
    return node.map(findButton).find(Boolean);
  }
  if (!node || typeof node !== 'object' || !('props' in node)) return undefined;
  const element = node as TestElement;
  return element.type === 'button' ? element : findButton(element.props.children);
}

const user = {
  id: '3b821275-20b7-4e7f-9d61-36cb36d1bf98',
  email: 'customer@example.com', full_name: 'Customer', status: 'active',
};
let fetchMock: ReturnType<typeof vi.fn>;
let promptMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  seam.stateIndex = 0;
  seam.users = [user];
  seam.notify.mockReset();
  seam.listUsers.mockReset().mockResolvedValue([user]);
  promptMock = vi.fn();
  fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ user_id: user.id, status: 'suspended' }), {
    headers: { 'Content-Type': 'application/json' },
  }));
  vi.stubGlobal('window', { prompt: promptMock });
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

// Deterministic component-handler tests, not browser end-to-end tests.
async function clickToggle() {
  const button = findButton(AdminCustomersPage());
  expect(button).toBeDefined();
  await button!.props.onClick!();
}

describe('admin account status contract', () => {
  it.each([
    ['active', 'suspended'],
    ['suspended', 'active'],
  ])('changes %s to %s with a trimmed audit reason', async (current, next) => {
    seam.users = [{ ...user, status: current }];
    promptMock.mockReturnValue('  Reviewed by administrator  ');
    await clickToggle();
    expect(fetchMock).toHaveBeenCalledOnce();
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toContain(`/admin/users/${user.id}/status`);
    expect(init.method).toBe('PATCH');
    expect(JSON.parse(init.body)).toEqual({ status: next, reason: 'Reviewed by administrator' });
    expect(seam.listUsers).toHaveBeenCalledOnce();
    expect(seam.notify).toHaveBeenCalledWith(expect.stringContaining(`sang ${next}`));
  });

  it('does not send a request or announce success when the prompt is cancelled', async () => {
    promptMock.mockReturnValue(null);
    await clickToggle();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(seam.listUsers).not.toHaveBeenCalled();
    expect(seam.notify).not.toHaveBeenCalled();
  });

  it.each(['', '   ', 'ab', 'a'.repeat(501)])('rejects an invalid audit reason (%s)', async (reason) => {
    promptMock.mockReturnValue(reason);
    await clickToggle();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(seam.notify).toHaveBeenCalledWith('Lý do phải có từ 3 đến 500 ký tự.');
  });

  it('does not refresh or announce success after an API rejection', async () => {
    promptMock.mockReturnValue('Account policy violation');
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ detail: 'Forbidden' }), { status: 403 }));
    await clickToggle();
    expect(seam.listUsers).not.toHaveBeenCalled();
    expect(seam.notify).toHaveBeenCalledExactlyOnceWith('Cập nhật trạng thái thất bại');
  });
});
