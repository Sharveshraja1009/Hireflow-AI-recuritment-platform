import axios, { AxiosError } from 'axios';
import { useCallback, useEffect, useRef, useState } from 'react';

export const TOKEN_KEY = 'hf_token';

export const api = axios.create({ baseURL: '/api', timeout: 60000 });

api.interceptors.request.use((cfg) => {
  const t = localStorage.getItem(TOKEN_KEY);
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

api.interceptors.response.use(
  (r) => r,
  (err: AxiosError) => {
    if (err.response?.status === 401 && !String(err.config?.url).includes('/auth/login')) {
      localStorage.removeItem(TOKEN_KEY);
      if (!window.location.pathname.startsWith('/login')) window.location.assign('/login');
    }
    return Promise.reject(err);
  },
);

export function errMsg(e: unknown): string {
  const ax = e as AxiosError<{ detail?: unknown }>;
  const d = ax?.response?.data?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map((x: any) => x.msg || String(x)).join('; ');
  if (ax?.code === 'ERR_NETWORK') return 'Cannot reach the HireFlow server. Is the backend running?';
  return ax?.message || 'Something went wrong';
}

/** Small data-fetching hook with loading / error / reload. */
export function useApi<T>(url: string | null, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState<boolean>(!!url);
  const [error, setError] = useState<string | null>(null);
  const seq = useRef(0);

  const load = useCallback(
    async (silent = false) => {
      if (!url) return;
      const id = ++seq.current;
      if (!silent) setLoading(true);
      try {
        const r = await api.get<T>(url);
        if (id === seq.current) {
          setData(r.data);
          setError(null);
        }
      } catch (e) {
        if (id === seq.current) setError(errMsg(e));
      } finally {
        if (id === seq.current) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [url, ...deps],
  );

  useEffect(() => {
    load();
  }, [load]);

  return { data, loading, error, reload: load, setData };
}

/** Fetch a protected file (resume / eml) and return an object URL. */
export async function fetchBlobUrl(url: string): Promise<string> {
  const r = await api.get(url, { responseType: 'blob' });
  return URL.createObjectURL(r.data);
}

export async function downloadFile(url: string, filename: string) {
  const href = await fetchBlobUrl(url);
  const a = document.createElement('a');
  a.href = href;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(href), 5000);
}
