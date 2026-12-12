import axios from 'axios';
import { safeStorage } from '@/utils/safeStorage';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
});

api.interceptors.request.use((config) => {
  const token = safeStorage.getItem('netinfrax_access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let refreshPromise = null;

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && !original?._retry && !original?.url?.includes('/auth/')) {
      const refreshToken = safeStorage.getItem('netinfrax_refresh_token');
      if (refreshToken) {
        original._retry = true;
        try {
          if (!refreshPromise) {
            refreshPromise = axios
              .post(`${API_BASE_URL}/auth/refresh`, { refresh_token: refreshToken })
              .finally(() => {
                refreshPromise = null;
              });
          }
          const res = await refreshPromise;
          safeStorage.setItem('netinfrax_access_token', res.data.access_token);
          safeStorage.setItem('netinfrax_refresh_token', res.data.refresh_token);
          original.headers.Authorization = `Bearer ${res.data.access_token}`;
          return api(original);
        } catch {
          safeStorage.removeItem('netinfrax_access_token');
          safeStorage.removeItem('netinfrax_refresh_token');
        }
      }
    }
    return Promise.reject(error);
  }
);
