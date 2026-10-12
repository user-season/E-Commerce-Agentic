import { opsRequestJson } from './opsAuth';

const DASHBOARD_ENDPOINT = '/dashboard/revenue';

function normalizeMetricRow(row) {
  return {
    ...row,
    name: row.name ?? '',
    revenue: Number(row.revenue ?? 0),
    orders: Number(row.orders ?? 0),
    profit: Number(row.profit ?? 0),
  };
}

export async function fetchRevenueDashboard({
  lookbackDays = 30,
} = {}) {
  const safeLookbackDays = Number(lookbackDays);

  if (!Number.isInteger(safeLookbackDays) || safeLookbackDays <= 0) {
    throw new Error('lookbackDays phải là số nguyên dương.');
  }

  const params = new URLSearchParams({
    lookback_days: String(safeLookbackDays),
  });

  const payload = await opsRequestJson(
    `${DASHBOARD_ENDPOINT}?${params.toString()}`
  );

  return {
    daily: (payload.daily ?? []).map((row) => ({
      ...normalizeMetricRow(row),
      date: row.date ?? '',
      dayIndex: Number(row.dayIndex ?? 0),
    })),
    byRegion: (payload.by_region ?? []).map(normalizeMetricRow),
    byProduct: (payload.by_product ?? []).map(normalizeMetricRow),
    meta: payload.meta ?? {},
  };
}
