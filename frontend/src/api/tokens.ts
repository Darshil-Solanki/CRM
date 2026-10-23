// Tokens live in localStorage so a page reload keeps the session.
// Trade-off: any script on the page can read them. An httpOnly cookie is the
// safer option for a production app; see the README.
const ACCESS_KEY = "crm.access";
const REFRESH_KEY = "crm.refresh";

function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    // Storage can be blocked (private mode, disabled site data).
    return null;
  }
}

function write(key: string, value: string | null): void {
  try {
    if (value === null) {
      window.localStorage.removeItem(key);
    } else {
      window.localStorage.setItem(key, value);
    }
  } catch {
    // Ignore; the user will simply need to sign in again after a reload.
  }
}

export const tokens = {
  access: (): string | null => read(ACCESS_KEY),
  refresh: (): string | null => read(REFRESH_KEY),
  save(access: string, refresh: string): void {
    write(ACCESS_KEY, access);
    write(REFRESH_KEY, refresh);
  },
  clear(): void {
    write(ACCESS_KEY, null);
    write(REFRESH_KEY, null);
  },
};
