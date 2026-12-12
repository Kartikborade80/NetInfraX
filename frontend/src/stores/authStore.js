import { create } from 'zustand';
import { api } from '@/api/client';
import { safeStorage } from '@/utils/safeStorage';

const savedUser = (() => {
  try {
    return JSON.parse(safeStorage.getItem('netinfrax_user') || 'null');
  } catch {
    return null;
  }
})();

const savedTheme = safeStorage.getItem('netinfrax_theme') || 'dark';
if (typeof document !== 'undefined') {
  document.documentElement.classList.toggle('dark', savedTheme === 'dark');
}

export const useAuthStore = create((set, get) => ({
  user: savedUser,
  accessToken: safeStorage.getItem('netinfrax_access_token'),
  refreshToken: safeStorage.getItem('netinfrax_refresh_token'),
  theme: savedTheme,
  sidebarCollapsed: false,

  setAuthPayload: (payload) => {
    if (payload.access_token) {
      safeStorage.setItem('netinfrax_access_token', payload.access_token);
    }
    if (payload.refresh_token) {
      safeStorage.setItem('netinfrax_refresh_token', payload.refresh_token);
    }
    if (payload.user) {
      safeStorage.setItem('netinfrax_user', JSON.stringify(payload.user));
    }
    set({
      accessToken: payload.access_token || get().accessToken,
      refreshToken: payload.refresh_token || get().refreshToken,
      user: payload.user || get().user,
    });
  },

  fetchMe: async () => {
    const res = await api.get('/auth/me');
    safeStorage.setItem('netinfrax_user', JSON.stringify(res.data));
    set({ user: res.data });
    return res.data;
  },

  logout: async () => {
    const refreshToken = get().refreshToken;
    try {
      if (refreshToken) {
        await api.post('/auth/logout', { refresh_token: refreshToken });
      }
    } catch {
      // ignore network failure during local session cleanup
    }
    safeStorage.removeItem('netinfrax_access_token');
    safeStorage.removeItem('netinfrax_refresh_token');
    safeStorage.removeItem('netinfrax_user');
    set({ user: null, accessToken: null, refreshToken: null });
  },

  toggleTheme: () => {
    const next = get().theme === 'dark' ? 'light' : 'dark';
    safeStorage.setItem('netinfrax_theme', next);
    if (typeof document !== 'undefined') {
      document.documentElement.classList.toggle('dark', next === 'dark');
    }
    set({ theme: next });
  },

  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),

  hasPermission: (permission) => {
    const perms = get().user?.role?.permissions || [];
    return perms.includes('*') || perms.includes(permission);
  },

  hasRole: (roleName) => get().user?.role?.name === roleName,
}));
