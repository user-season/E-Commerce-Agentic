import { beforeEach, describe, expect, it, vi } from 'vitest';
const seam = vi.hoisted(() => ({ slots: [] as any[], cursor: 0, effects: [] as Array<() => void>, fetch: vi.fn() }));
vi.mock('react', () => ({
  useState(initial: any) {
    const i = seam.cursor++;
    if (!(i in seam.slots)) seam.slots[i] = initial;
    return [seam.slots[i], (next: any) => { seam.slots[i] = typeof next === 'function' ? next(seam.slots[i]) : next; }];
  },
  useEffect(effect: () => any, deps: unknown[]) {
    const i = seam.cursor++; const previous = seam.slots[i];
    if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) {
      previous?.cleanup?.(); const state = { deps, cleanup: undefined as any }; seam.slots[i] = state;
      seam.effects.push(() => { state.cleanup = effect(); });
    }
  },
}));
vi.mock('../src/lib/api', () => ({ ApiError: class extends Error { constructor(public status: number, message: string) { super(message); } } }));
import { ApiError } from '../src/lib/api';
import { useAdminDetail } from '../src/features/admin/hooks/useAdminDetail';
const render = (id: string | undefined = 'first') => {
  seam.cursor = 0; const result = useAdminDetail(id, seam.fetch);
  seam.effects.splice(0).forEach((effect) => effect()); return result;
};
const settle = async () => { for (let i = 0; i < 6; i++) await Promise.resolve(); };
beforeEach(() => { seam.slots = []; seam.effects = []; seam.cursor = 0; seam.fetch.mockReset(); });

describe('admin detail loading', () => {
  it('loads only the selected record', async () => {
    seam.fetch.mockResolvedValue({ name: 'First' }); render(); await settle();
    expect(render().data).toEqual({ name: 'First' }); expect(seam.fetch).toHaveBeenCalledExactlyOnceWith('first');
  });
  it('hides old data immediately and ignores stale responses after route changes', async () => {
    let resolveFirst!: (data: any) => void;
    seam.fetch.mockReturnValueOnce(new Promise((done) => { resolveFirst = done; })).mockResolvedValueOnce({ name: 'Second' });
    render(); expect(render('second').data).toBeNull(); await settle();
    resolveFirst({ name: 'First' }); await settle();
    expect(render('second').data).toEqual({ name: 'Second' });
  });
  it('does not flash previously loaded data when a different record is opened', async () => {
    seam.fetch.mockResolvedValueOnce({ name: 'First' }).mockReturnValueOnce(new Promise(() => {}));
    render(); await settle(); expect(render().data).toEqual({ name: 'First' });
    const next = render('second'); expect(next.data).toBeNull(); expect(next.loading).toBe(true);
  });
  it('ignores a pending request after unmount', async () => {
    let resolve!: (data: any) => void;
    seam.fetch.mockReturnValue(new Promise((done) => { resolve = done; }));
    render(); seam.slots.forEach((slot) => slot?.cleanup?.());
    const before = seam.slots[0]; resolve({ name: 'Too late' }); await settle();
    expect(seam.slots[0]).toBe(before);
  });
  it('exposes a clear missing-record state and supports retry', async () => {
    seam.fetch.mockRejectedValueOnce(new ApiError(404, 'Missing')).mockResolvedValueOnce({ name: 'Recovered' });
    render(); await settle(); const failed = render();
    expect(failed.error).toContain('Không tìm thấy'); failed.retry(); render(); await settle();
    expect(render().data).toEqual({ name: 'Recovered' });
  });
  it('handles network failures without presenting an empty record', async () => {
    seam.fetch.mockRejectedValue(new Error('offline')); render(); await settle();
    expect(render().error).toContain('Không thể tải'); expect(render().data).toBeNull();
  });
  it('does not fetch without a record id', async () => {
    render(''); await settle(); expect(seam.fetch).not.toHaveBeenCalled(); expect(render('').error).toContain('Thiếu mã');
  });
});
