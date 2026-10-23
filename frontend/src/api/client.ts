import { tokens } from "./tokens";

const BASE = "/api/v1";

export class ApiError extends Error {
  readonly status: number;
  readonly body: unknown;

  constructor(status: number, message: string, body: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

// Shared so that several requests failing at once trigger a single refresh.
let refreshing: Promise<boolean> | null = null;

async function refreshAccessToken(): Promise<boolean> {
  const refresh = tokens.refresh();
  if (!refresh) return false;

  const res = await fetch(`${BASE}/auth/token/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh }),
  });
  if (!res.ok) {
    tokens.clear();
    return false;
  }
  const data = (await res.json()) as { access: string; refresh?: string };
  // The server rotates refresh tokens, so keep the new one when it is sent.
  tokens.save(data.access, data.refresh ?? refresh);
  return true;
}

function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  // FormData bodies (file uploads) need the browser to set the multipart boundary.
  if (init.body !== undefined && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const access = tokens.access();
  if (access) headers.set("Authorization", `Bearer ${access}`);
  return fetch(`${BASE}${path}`, { ...init, headers });
}

function messageFrom(body: unknown, fallback: string): string {
  if (body && typeof body === "object") {
    const record = body as Record<string, unknown>;
    if (typeof record.detail === "string") return record.detail;
    // Field errors look like { field: ["message"] }; show the first one.
    for (const value of Object.values(record)) {
      if (Array.isArray(value) && typeof value[0] === "string") return value[0];
    }
  }
  return fallback;
}

// Sends a request and, on a 401, refreshes the access token once and retries.
async function authorized(path: string, init: RequestInit): Promise<Response> {
  let res = await send(path, init);

  // Retry once with a fresh access token. Login and refresh requests are
  // excluded, since a 401 there means bad credentials, not an expired token.
  const canRefresh = !path.startsWith("/auth/token") && tokens.refresh() !== null;
  if (res.status === 401 && canRefresh && (await sharedRefresh())) {
    res = await send(path, init);
  }
  return res;
}

// Several callers may need a new token at the same moment; they share one refresh.
export function sharedRefresh(): Promise<boolean> {
  refreshing ??= refreshAccessToken().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await authorized(path, init);
  if (res.status === 204) return undefined as T;

  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiError(res.status, messageFrom(body, res.statusText), body);
  }
  return body as T;
}

// Follows `next` links until every page of a list is loaded. Used where the UI
// needs the whole list, such as the pipeline board.
export async function fetchAllPages<T>(path: string): Promise<{ count: number; results: T[] }> {
  const results: T[] = [];
  let next: string | null = path;
  let count = 0;
  while (next) {
    const page: { count: number; next: string | null; results: T[] } = await apiFetch(next);
    results.push(...page.results);
    count = page.count;
    next = page.next ? apiPath(page.next) : null;
  }
  return { count, results };
}

// DRF returns absolute `next` URLs; apiFetch takes paths relative to the API base.
export function apiPath(url: string): string {
  const parsed = new URL(url, window.location.origin);
  const path = parsed.pathname.startsWith(BASE)
    ? parsed.pathname.slice(BASE.length)
    : parsed.pathname;
  return path + parsed.search;
}

// Downloads a file that needs the bearer token, so a plain link would not work.
export async function downloadFile(path: string, filename: string): Promise<void> {
  const res = await authorized(path, {});
  if (!res.ok) {
    const body: unknown = await res.json().catch(() => null);
    throw new ApiError(res.status, messageFrom(body, res.statusText), body);
  }
  const url = URL.createObjectURL(await res.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
