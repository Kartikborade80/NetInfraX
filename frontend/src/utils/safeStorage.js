const memoryFallback = new Map();

function hasWorkingStorage() {
  try {
    return (
      typeof window !== 'undefined' &&
      window.localStorage &&
      typeof window.localStorage.getItem === 'function' &&
      typeof window.localStorage.setItem === 'function'
    );
  } catch {
    return false;
  }
}

export const safeStorage = {
  getItem(key) {
    if (hasWorkingStorage()) return window.localStorage.getItem(key);
    return memoryFallback.has(key) ? memoryFallback.get(key) : null;
  },
  setItem(key, value) {
    if (hasWorkingStorage()) {
      window.localStorage.setItem(key, String(value));
    } else {
      memoryFallback.set(key, String(value));
    }
  },
  removeItem(key) {
    if (hasWorkingStorage()) {
      window.localStorage.removeItem(key);
    } else {
      memoryFallback.delete(key);
    }
  },
  clear() {
    if (hasWorkingStorage()) {
      window.localStorage.clear();
    } else {
      memoryFallback.clear();
    }
  },
};
