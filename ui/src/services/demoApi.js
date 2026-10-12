import { opsRequestJson } from './opsAuth';

export async function fetchScenario() {
  return opsRequestJson('/demo/scenario');
}

export async function setScenario(mode) {
  return opsRequestJson('/demo/scenario', {
    method: 'POST',
    body: JSON.stringify({ mode }),
  });
}

export async function fetchDemoEvents({
  limit = 25,
  lookbackMinutes = 15,
} = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    lookback_minutes: String(lookbackMinutes),
  });

  return opsRequestJson(`/demo/events?${params.toString()}`);
}

export async function fetchDemoTimeseries({
  lookbackMinutes = 15,
} = {}) {
  const params = new URLSearchParams({
    lookback_minutes: String(lookbackMinutes),
  });

  return opsRequestJson(`/demo/timeseries?${params.toString()}`);
}

export async function resetDemoData() {
  return opsRequestJson('/demo/reset', {
    method: 'POST',
  });
}

export async function analyzeIncident({
  alertType = 'auto',
  lookbackMinutes = 15,
} = {}) {
  return opsRequestJson('/analyze', {
    method: 'POST',
    body: JSON.stringify({
      alert_type: alertType,
      lookback_minutes: lookbackMinutes,
    }),
  });
}
