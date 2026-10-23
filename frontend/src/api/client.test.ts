import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiFetch, apiPath, fetchAllPages } from "./client";
import { tokens } from "./tokens";

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("apiFetch", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    window.localStorage.clear();
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("sends the access token as a bearer header", async () => {
    tokens.save("access-1", "refresh-1");
    fetchMock.mockResolvedValueOnce(json({ ok: true }));

    await apiFetch("/dashboard/");

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/dashboard/");
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer access-1");
  });

  it("refreshes an expired access token once and retries the request", async () => {
    tokens.save("expired", "refresh-1");
    fetchMock
      .mockResolvedValueOnce(json({ detail: "expired" }, 401))
      .mockResolvedValueOnce(json({ access: "fresh", refresh: "refresh-2" }))
      .mockResolvedValueOnce(json({ id: 1 }));

    const result = await apiFetch<{ id: number }>("/orders/1/");

    expect(result).toEqual({ id: 1 });
    expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/auth/token/refresh/");
    expect(tokens.access()).toBe("fresh");
    expect(tokens.refresh()).toBe("refresh-2");
  });

  it("clears tokens when the refresh token is rejected", async () => {
    tokens.save("expired", "dead-refresh");
    fetchMock
      .mockResolvedValueOnce(json({ detail: "expired" }, 401))
      .mockResolvedValueOnce(json({ detail: "invalid" }, 401));

    await expect(apiFetch("/orders/")).rejects.toMatchObject({ status: 401 });
    expect(tokens.refresh()).toBeNull();
  });

  it("does not try to refresh when signing in with bad credentials", async () => {
    tokens.save("a", "r");
    fetchMock.mockResolvedValueOnce(json({ detail: "No active account" }, 401));

    await expect(
      apiFetch("/auth/token/", { method: "POST", body: JSON.stringify({}) }),
    ).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("surfaces the server's detail message on errors", async () => {
    fetchMock.mockResolvedValueOnce(
      json({ detail: "This customer has orders and cannot be deleted." }, 409),
    );

    await expect(apiFetch("/customers/1/", { method: "DELETE" })).rejects.toThrow(
      "This customer has orders and cannot be deleted.",
    );
  });

  it("returns undefined for 204 responses", async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await expect(apiFetch("/orders/1/", { method: "DELETE" })).resolves.toBeUndefined();
  });

  it("loads every page of a list by following next links", async () => {
    fetchMock
      .mockResolvedValueOnce(
        json({ count: 3, next: "http://localhost/api/v1/orders/?page=2", results: [1, 2] }),
      )
      .mockResolvedValueOnce(json({ count: 3, next: null, results: [3] }));

    const all = await fetchAllPages<number>("/orders/");

    expect(all).toEqual({ count: 3, results: [1, 2, 3] });
    expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/orders/?page=2");
  });

  it("does not force a JSON content type on file uploads", async () => {
    fetchMock.mockResolvedValueOnce(json({ id: 1 }, 201));
    const body = new FormData();
    body.append("file", new Blob(["x"]), "x.txt");

    await apiFetch("/customers/1/attachments/", { method: "POST", body });

    expect(new Headers(fetchMock.mock.calls[0][1].headers).get("Content-Type")).toBeNull();
  });
});

describe("apiPath", () => {
  it("turns an absolute API URL into a path below the API base", () => {
    expect(apiPath("https://crm.example.com/api/v1/customers/?page=3&search=a")).toBe(
      "/customers/?page=3&search=a",
    );
  });
});
