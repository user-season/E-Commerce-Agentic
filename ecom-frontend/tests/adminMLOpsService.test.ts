import { afterEach, describe, expect, it, vi } from 'vitest';
import { createTrainingJob } from '../src/lib/api/services/adminService';

afterEach(() => vi.unstubAllGlobals());

describe('admin MLOps training API contract', () => {
  it('sends only dataset_id and reads the backend job_id response', async () => {
    const body = {
      job_id: 'job-123',
      status: 'queued',
      stage: 'queued',
      dataset_id: 'dataset-123',
      result: null,
      error: null,
      events: [],
      created_at: '2026-11-14T00:00:00Z',
      started_at: null,
      heartbeat_at: null,
      finished_at: null,
    };
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), {
      status: 202,
      headers: { 'Content-Type': 'application/json' },
    }));
    vi.stubGlobal('fetch', fetch);

    const created = await createTrainingJob({ dataset_id: 'dataset-123' });

    expect(created.job_id).toBe('job-123');
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ dataset_id: 'dataset-123' });
  });
});
