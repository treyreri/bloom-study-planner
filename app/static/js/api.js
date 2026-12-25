// REST client for /api/v1/: JSON in and out, cookie auth + CSRF header, 401 → login page.
// Error texts come translated from the server (lang cookie); generic ones from the locales.
import { t } from './i18n.js';

const BASE = '/api/v1/';

function cookie(name) {
  const match = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'));
  return match ? decodeURIComponent(match[1]) : '';
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

/** Human-readable text from FastAPI's {"detail": ...} (a string or a list of validation errors). */
export function errorMessage(data, status) {
  const detail = data && data.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail.map((e) => String(e.msg || '').replace(/^Value error, /, '')).join(' ');
  }
  return t('errors.generic');
}

export function loginUrl() {
  return '/login/?next=' + encodeURIComponent(location.pathname + location.search);
}

/**
 * api('tasks/', {method: 'POST', body: {...}}) → parsed JSON (null for 204).
 * body may be a plain object (sent as JSON), FormData or URLSearchParams.
 */
export async function api(path, { method = 'GET', body, query } = {}) {
  let url = path.startsWith('/') ? path : BASE + path;
  if (query) {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(query)) {
      if (value !== null && value !== undefined && value !== '') params.set(key, value);
    }
    const qs = params.toString();
    if (qs) url += (url.includes('?') ? '&' : '?') + qs;
  }
  const headers = { Accept: 'application/json' };
  if (!['GET', 'HEAD'].includes(method)) headers['X-CSRF-Token'] = cookie('csrf_token');
  let payload = body;
  if (body && !(body instanceof FormData) && !(body instanceof URLSearchParams)) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(url, { method, headers, body: payload, credentials: 'same-origin' });
  } catch {
    throw new ApiError(t('errors.network'), 0, null);
  }
  if (response.status === 401 && !url.includes('/auth/')) {
    location.href = loginUrl();
    throw new ApiError(t('errors.loginAgain'), 401, null);
  }
  // like the old client: task/deadline changes refresh the notification bell
  const changesBell = method !== 'GET' && /^(tasks|deadlines)\//.test(path);
  if (response.status === 204) {
    if (changesBell) window.dispatchEvent(new Event('bloom:data-changed'));
    return null;
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(errorMessage(data, response.status), response.status, data);
  if (changesBell) window.dispatchEvent(new Event('bloom:data-changed'));
  return data;
}

/** All pages of a paginated list ({items, total, page, pages}) or a plain list. */
export async function getAll(path, query = {}) {
  const first = await api(path, { query });
  if (Array.isArray(first)) return first;
  const items = [...first.items];
  for (let page = 2; page <= first.pages; page++) {
    const next = await api(path, { query: { ...query, page } });
    items.push(...next.items);
  }
  return items;
}
