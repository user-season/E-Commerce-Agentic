const SESSION_KEY = 'commerce.session.v1';
const GUEST_TOKEN_KEY = 'commerce.guest-token.v1';

export function getSession() {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY)) || null;
  } catch {
    return null;
  }
}

export function saveSession(session) {
  if (session) localStorage.setItem(SESSION_KEY, JSON.stringify(session));
  else localStorage.removeItem(SESSION_KEY);
  window.dispatchEvent(new Event('commerce-session'));
}

export function getGuestToken() {
  return localStorage.getItem(GUEST_TOKEN_KEY) || '';
}

export function saveGuestToken(token) {
  if (token) localStorage.setItem(GUEST_TOKEN_KEY, token);
  else localStorage.removeItem(GUEST_TOKEN_KEY);
}

async function parseResponse(response) {
  if (response.status === 204) return null;
  const contentType = response.headers.get('content-type') || '';
  return contentType.includes('application/json') ? response.json() : response.text();
}

async function request(path, options = {}, allowRefresh = true) {
  const session = getSession();
  const response = await fetch(path, {
    ...options,
    headers: {
      Accept: 'application/json',
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(session?.access_token ? { Authorization: `Bearer ${session.access_token}` } : {}),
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
      return request(path, options, false);
    }
    saveSession(null);
  }

  const payload = await parseResponse(response);
  if (!response.ok) {
    const message = typeof payload === 'object' ? payload?.detail : payload;
    throw new Error(Array.isArray(message) ? message.map((item) => item.msg).join(', ') : message || `Request failed (${response.status})`);
  }
  return payload;
}

const query = (params) => {
  const result = new URLSearchParams();
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) result.set(key, String(value));
  });
  return result.toString();
};

async function guestRequest(path, options = {}) {
  const token = getGuestToken();
  const payload = await request(path, {
    ...options,
    headers: {
      ...(token ? { 'X-Guest-Token': token } : {}),
      ...(options.headers || {}),
    },
  });
  if (payload?.guest_token) saveGuestToken(payload.guest_token);
  return payload;
}

export const commerceApi = {
  facets: () => request('/api/v1/catalog/facets'),
  products: (params) => request(`/api/v1/catalog/products?${query(params)}`),
  product: (id) => request(`/api/v1/catalog/products/${id}`),
  register: (body) => request('/api/v1/auth/register', { method: 'POST', body: JSON.stringify(body) }),
  login: (body) => request('/api/v1/auth/login', { method: 'POST', body: JSON.stringify(body) }),
  logout: (refreshToken) => request('/api/v1/auth/logout', { method: 'POST', body: JSON.stringify({ refresh_token: refreshToken }) }),
  me: () => request('/api/v1/auth/me'),
  guestCart: () => guestRequest('/api/v1/guest/cart'),
  addGuestCart: (body) => guestRequest('/api/v1/guest/cart/items', { method: 'POST', body: JSON.stringify(body) }),
  updateGuestCart: (id, quantity) => guestRequest(`/api/v1/guest/cart/items/${id}`, { method: 'PATCH', body: JSON.stringify({ quantity }) }),
  removeGuestCart: (id) => guestRequest(`/api/v1/guest/cart/items/${id}`, { method: 'DELETE' }),
  mergeGuestCart: (guestToken) => request('/api/v1/guest/cart/merge', { method: 'POST', body: JSON.stringify({ guest_token: guestToken }) }),
  cart: () => request('/api/v1/cart'),
  addCart: (body) => request('/api/v1/cart/items', { method: 'POST', body: JSON.stringify(body) }),
  updateCart: (id, quantity) => request(`/api/v1/cart/items/${id}`, { method: 'PATCH', body: JSON.stringify({ quantity }) }),
  removeCart: (id) => request(`/api/v1/cart/items/${id}`, { method: 'DELETE' }),
  addresses: () => request('/api/v1/addresses'),
  createAddress: (body) => request('/api/v1/addresses', { method: 'POST', body: JSON.stringify(body) }),
  checkout: (body) => request('/api/v1/checkout', { method: 'POST', body: JSON.stringify(body) }),
  guestCheckout: (body) => guestRequest('/api/v1/checkout/guest', { method: 'POST', body: JSON.stringify(body) }),
  orders: (status = '') => request(`/api/v1/orders?${query({ status })}`),
  order: (id) => request(`/api/v1/orders/${id}`),
  orderTracking: (id) => request(`/api/v1/orders/${id}/tracking`),
  confirmPayment: (id, status) => request(`/api/v1/orders/${id}/payment`, { method: 'POST', body: JSON.stringify({ status }) }),
  cancelOrder: (id) => request(`/api/v1/orders/${id}/cancel`, { method: 'POST' }),
  validateVoucher: (body) => request('/api/v1/vouchers/validate', { method: 'POST', body: JSON.stringify(body) }),
  wishlist: () => request('/api/v1/wishlist'),
  addWishlist: (id) => request(`/api/v1/wishlist/${id}`, { method: 'PUT' }),
  removeWishlist: (id) => request(`/api/v1/wishlist/${id}`, { method: 'DELETE' }),
  createReview: (productId, body) => request(`/api/v1/products/${productId}/reviews`, { method: 'POST', body: JSON.stringify(body) }),
  customerAssistant: (question) => request('/api/v1/assistants/customer-support', { method: 'POST', body: JSON.stringify({ question }) }),
  notifications: () => request('/api/v1/notifications'),
  openConversation: (storeSlug) => request(`/api/v1/stores/${storeSlug}/conversations`, { method: 'POST' }),
  conversationMessages: (id) => request(`/api/v1/conversations/${id}/messages`),
  sendMessage: (id, content) => request(`/api/v1/conversations/${id}/messages`, { method: 'POST', body: JSON.stringify({ content }) }),
  updateProfile: (body) => request('/api/v1/auth/me', { method: 'PATCH', body: JSON.stringify(body) }),
  changePassword: (body) => request('/api/v1/auth/password', { method: 'POST', body: JSON.stringify(body) }),
  sellerDashboard: () => request('/api/v1/seller/dashboard'),
  sellerForecasts: () => request('/api/v1/seller/forecasts'),
  sellerAssistant: (question) => request('/api/v1/assistants/seller-copilot', { method: 'POST', body: JSON.stringify({ question }) }),
  sellerProducts: () => request('/api/v1/seller/products'),
  sellerOrders: () => request('/api/v1/seller/orders'),
  sellerReturns: (status = '') => request(`/api/v1/seller/returns?${query({ status })}`),
  sellerReviews: () => request('/api/v1/seller/reviews'),
  sellerReplyReview: (id, reply) => request(`/api/v1/seller/reviews/${id}/reply`, { method: 'PATCH', body: JSON.stringify({ reply }) }),
  sellerVouchers: () => request('/api/v1/seller/vouchers'),
  sellerCreateVoucher: (body) => request('/api/v1/seller/vouchers', { method: 'POST', body: JSON.stringify(body) }),
  sellerWithdrawals: () => request('/api/v1/seller/finance/withdrawals'),
  sellerRequestWithdrawal: (body) => request('/api/v1/seller/finance/withdrawals', { method: 'POST', body: JSON.stringify(body) }),
  sellerCreateProduct: (body) => request('/api/v1/seller/products', { method: 'POST', body: JSON.stringify(body) }),
  sellerOrderStatus: (id, body) => request(`/api/v1/seller/orders/${id}/status`, { method: 'PATCH', body: JSON.stringify(body) }),
  adminDashboard: () => request('/api/v1/admin/dashboard'),
  adminCategories: () => request('/api/v1/admin/categories'),
  adminCreateCategory: (body) => request('/api/v1/admin/categories', { method: 'POST', body: JSON.stringify(body) }),
  adminBrands: () => request('/api/v1/admin/brands'),
  adminCreateBrand: (body) => request('/api/v1/admin/brands', { method: 'POST', body: JSON.stringify(body) }),
  adminContent: (placement = '') => request(`/api/v1/admin/content?${query({ placement })}`),
  adminUpsertContent: (body) => request('/api/v1/admin/content', { method: 'POST', body: JSON.stringify(body) }),
  adminSettings: () => request('/api/v1/admin/settings'),
  adminSetSetting: (key, value) => request(`/api/v1/admin/settings/${key}`, { method: 'PUT', body: JSON.stringify({ value }) }),
  adminPayouts: (status = '') => request(`/api/v1/admin/payouts?${query({ status })}`),
  adminPayoutStatus: (id, status, resolution_note = '') => request(`/api/v1/admin/payouts/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status, resolution_note }) }),
  adminCreateVoucher: (body) => request('/api/v1/admin/vouchers', { method: 'POST', body: JSON.stringify(body) }),
  adminStores: (status = '') => request(`/api/v1/admin/stores?${query({ status })}`),
  adminProducts: (status = 'all') => request(`/api/v1/admin/products?${query({ status })}`),
  adminUsers: (role = '', status = '') => request(`/api/v1/admin/users?${query({ role, status })}`),
  adminUserStatus: (id, status, reason = '') => request(`/api/v1/admin/users/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status, reason }) }),
  moderateStore: (id, status, reason = '') => request(`/api/v1/admin/stores/${id}/approval`, { method: 'PATCH', body: JSON.stringify({ status, reason }) }),
  moderateProduct: (id, status, reason = '') => request(`/api/v1/admin/products/${id}/moderation`, { method: 'PATCH', body: JSON.stringify({ status, reason }) }),
};
