import type { CheckoutRequest } from '../../../lib/api/services/ordersService';

const storageKey = (account: string) => `naoh:pending-checkout:v1:${account}`;

/** No tokens or contact details: only the original consent payload for safe retries. */
export function readPendingCheckout(account: string): CheckoutRequest | null {
  if (!account) return null;
  try {
    const value: unknown = JSON.parse(sessionStorage.getItem(storageKey(account)) || 'null');
    if (!value || typeof value !== 'object') return null;
    const request = value as CheckoutRequest;
    return typeof request.address_id === 'string' && request.payment_method === 'COD'
      && Array.isArray(request.cart_item_ids) && request.cart_item_ids.every((id) => typeof id === 'string')
      && typeof request.expected_total === 'string' && /^\d+\.\d{2}$/.test(request.expected_total)
      && typeof request.quote_token === 'string' && /^[a-f0-9]{64}$/.test(request.quote_token)
      && typeof request.idempotency_key === 'string' ? request : null;
  } catch { return null; }
}

export function storePendingCheckout(account: string, payload: CheckoutRequest | null) {
  if (!account) return;
  try {
    if (payload) sessionStorage.setItem(storageKey(account), JSON.stringify(payload));
    else sessionStorage.removeItem(storageKey(account));
  } catch { /* In-memory retry still works if browser storage is unavailable. */ }
}
