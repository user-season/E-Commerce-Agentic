import { getSession, saveSession } from './commerceApi';

const OPS_ALLOWED_ROLES = new Set(['admin', 'staff']);

export function canAccessOps(session = getSession()) {
  return OPS_ALLOWED_ROLES.has(session?.user?.role);
}

export function getOpsSession() {
  return getSession();
}

async function parseResponse(response) {
  if (response.status === 204) return null;

  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return response.json();
  }

  return response.text();
}

function getErrorMessage(payload, status) {
  if (typeof payload === 'string') return payload;
  if (Array.isArray(payload?.detail)) {
    return payload.detail.map((item) => item.msg).join(', ');
  }
  return payload?.detail || `Request failed with status ${status}`;
}

export async function opsRequestJson(url, options = {}, allowRefresh = true) {
  const session = getSession();
  const response = await fetch(url, {
    ...options,
    headers: {
      Accept: 'application/json',
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(session?.access_token
        ? { Authorization: `Bearer ${session.access_token}` }
        : {}),
      ...(options.headers || {}),
    },
  });

  if (response.status === 401 && allowRefresh && session?.refresh_token) {
    const refreshResponse = await fetch('/api/v1/auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: session.refresh_token }),
    });

    if (refreshResponse.ok) {
      saveSession(await refreshResponse.json());
      return opsRequestJson(url, options, false);
    }

    saveSession(null);
  }

  const payload = await parseResponse(response);
  if (!response.ok) {
    if (response.status === 401) saveSession(null);
    throw new Error(getErrorMessage(payload, response.status));
  }

  return payload;
}
