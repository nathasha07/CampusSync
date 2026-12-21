import "@testing-library/jest-dom/vitest";

// Node.js 26 defines an own `localStorage` getter on globalThis that returns
// `undefined` unless `--localstorage-file` is passed, which breaks Vitest 2.1 +
// jsdom tests reading `localStorage`. Reuse jsdom's Storage if available;
// otherwise install a standards-compatible in-memory Storage for tests only.
function ensureTestLocalStorage(): void {
  if (typeof window === "undefined") {
    return;
  }

  let existing: Storage | undefined;
  try {
    existing = window.localStorage;
  } catch {
    existing = undefined;
  }

  if (existing && typeof existing.getItem === "function") {
    if (
      typeof globalThis.localStorage === "undefined" ||
      typeof globalThis.localStorage.getItem !== "function"
    ) {
      Object.defineProperty(globalThis, "localStorage", {
        value: existing,
        configurable: true,
        writable: true,
      });
    }
    return;
  }

  const store = new Map<string, string>();
  const memoryStorage: Storage = {
    get length() {
      return store.size;
    },
    clear() {
      store.clear();
    },
    getItem(key: string) {
      return store.has(key) ? store.get(key)! : null;
    },
    key(index: number) {
      return Array.from(store.keys())[index] ?? null;
    },
    removeItem(key: string) {
      store.delete(key);
    },
    setItem(key: string, value: string) {
      store.set(key, String(value));
    },
  };

  Object.defineProperty(globalThis, "localStorage", {
    value: memoryStorage,
    configurable: true,
    writable: true,
  });
  Object.defineProperty(window, "localStorage", {
    value: memoryStorage,
    configurable: true,
    writable: true,
  });
}

ensureTestLocalStorage();
