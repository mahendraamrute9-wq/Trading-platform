const rawApiUrl = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '');

export const API_BASE = rawApiUrl
  ? rawApiUrl.endsWith('/api')
    ? rawApiUrl
    : `${rawApiUrl}/api`
  : '/api';

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function getToken() {
  return localStorage.getItem('trademind_token');
}

async function request(path, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };

  const token = getToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const url = `${API_BASE}${path}`;
  let res;
  try {
    res = await fetch(url, {
      ...options,
      headers,
    });
  } catch (err) {
    throw new ApiError(
      `Unable to reach backend server (${url}). Verify VITE_API_URL and backend CORS settings.`,
      0
    );
  }

  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }

  if (!res.ok) {
    if (res.status === 404 && import.meta.env.PROD && !rawApiUrl) {
      throw new ApiError(
        'API request hit the frontend host (404). Set VITE_API_URL to your Render backend URL in Vercel and redeploy.',
        404
      );
    }

    const detail =
      typeof data?.detail === 'string'
        ? data.detail
        : Array.isArray(data?.detail)
          ? data.detail.map((e) => e.msg).join(', ')
          : typeof data?.message === 'string'
            ? data.message
            : typeof data?.error?.message === 'string'
              ? data.error.message
              : `Request failed (${res.status})`;
    throw new ApiError(detail, res.status);
  }

  return data;
}

export const api = {
  // Auth & Preferences
  register: (payload) =>
    request('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) =>
    request('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  logout: () => request('/auth/logout', { method: 'POST' }),
  changePassword: (payload) =>
    request('/auth/change-password', { method: 'POST', body: JSON.stringify(payload) }),
  recoverAccount: (payload) =>
    request('/auth/recover-account', { method: 'POST', body: JSON.stringify(payload) }),
  regenerateRecoveryCode: (payload) =>
    request('/auth/recovery-code/regenerate', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request('/auth/me'),
  getPreferences: () => request('/auth/preferences'),
  updatePreferences: (payload) =>
    request('/auth/preferences', { method: 'PUT', body: JSON.stringify(payload) }),

  // Admin
  adminListUsers: () => request('/admin/users'),
  adminUpdateUserStatus: (userId, status) =>
    request(`/admin/users/${encodeURIComponent(userId)}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  adminUpdateUserRole: (userId, role) =>
    request(`/admin/users/${encodeURIComponent(userId)}/role`, {
      method: 'PATCH',
      body: JSON.stringify({ role }),
    }),

  // Stocks
  searchStocks: (q = '', exchange = '') => {
    const params = new URLSearchParams();
    if (q) params.set('q', q);
    if (exchange) params.set('exchange', exchange);
    return request(`/stocks/search?${params.toString()}`);
  },
  getMarketOverview: () => request('/stocks/overview'),
  getStockInfo: (symbol, refresh = false) =>
    request(`/stocks/${encodeURIComponent(symbol)}?refresh=${refresh}`),
  getStockHistory: (symbol, period = '6mo') =>
    request(`/stocks/${encodeURIComponent(symbol)}/history?period=${period}`),

  // AI
  getPrediction: (symbol, horizonDays = 5) =>
    request(`/ai/predict/${encodeURIComponent(symbol)}?horizon_days=${horizonDays}`),
  getMyAIHistory: (limit = 20) => request(`/ai/my-history?limit=${limit}`),
  getAIPerformance: (symbol, horizonDays = 5, txCostBps = 10) =>
    request(
      `/ai/performance/${encodeURIComponent(symbol)}?horizon_days=${horizonDays}&transaction_cost_bps=${txCostBps}`
    ),

  // Paper Trading
  getPortfolio: () => request('/trading/portfolio'),
  placeOrder: (payload) =>
    request('/trading/order', { method: 'POST', body: JSON.stringify(payload) }),
  getOrders: (status = '') =>
    request(`/trading/orders${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  cancelOrder: (orderId) =>
    request(`/trading/orders/${orderId}/cancel`, { method: 'POST' }),
  resetPaperAccount: () => request('/trading/reset', { method: 'POST' }),

  // System & Stream
  getSystemStatus: () => request('/system/status'),
  getMarketStreamUrl: () => `${API_BASE}/stream/market`,

  // Watchlist
  getWatchlist: () => request('/watchlist'),
  addToWatchlist: (symbol) =>
    request('/watchlist', { method: 'POST', body: JSON.stringify({ symbol }) }),
  removeFromWatchlist: (symbol) =>
    request(`/watchlist/${encodeURIComponent(symbol)}`, { method: 'DELETE' }),
};
