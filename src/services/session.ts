import axios from 'axios';

export function hasValidToken(): boolean {
  const token = localStorage.getItem('access_token');
  if (!token) return false;
  try {
    const raw = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    const payload = JSON.parse(atob(raw));
    return typeof payload.exp === 'number' && payload.exp * 1000 > Date.now();
  } catch {
    return false;
  }
}

let pending: Promise<string> | null = null;
let pendingRefresh: string | null = null;

export function refreshSession(baseURL: string, rejectedAccess?: string): Promise<string> {
  const initialRefresh = localStorage.getItem('refresh_token');
  if (pending && pendingRefresh === initialRefresh) return pending;
  const run = async () => {
    // Web Locks coordinate rotation between tabs where supported.
    const refresh = localStorage.getItem('refresh_token');
    if (!refresh) throw new Error('No refresh token');
    const currentAccess = localStorage.getItem('access_token');
    if (hasValidToken() && currentAccess !== rejectedAccess) return currentAccess!;
    try {
      const response = await axios.post<{ access: string; refresh?: string }>(
        `${baseURL}/auth/token/refresh/`, { refresh }, { timeout: 15000 },
      );
      if (localStorage.getItem('refresh_token') !== refresh) {
        throw new Error('Session changed while refreshing');
      }
      if (typeof response.data.access !== 'string' || !response.data.access) {
        throw new Error('Invalid session response');
      }
      localStorage.setItem('access_token', response.data.access);
      localStorage.setItem('refresh_token', response.data.refresh || refresh);
      window.dispatchEvent(new Event('auth:login'));
      return response.data.access;
    } catch (error) {
      if (axios.isAxiosError(error) && [400, 401].includes(error.response?.status || 0)
          && localStorage.getItem('refresh_token') === refresh) {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        window.dispatchEvent(new Event('auth:logout'));
      }
      throw error;
    }
  };
  const work = Promise.resolve(typeof navigator !== 'undefined' && navigator.locks
    ? navigator.locks.request('ssb-session-refresh', run)
    : run()).then(value => value);
  const task = work.finally(() => {
    if (pending === task) { pending = null; pendingRefresh = null; }
  });
  pending = task;
  pendingRefresh = initialRefresh;
  return task;
}
