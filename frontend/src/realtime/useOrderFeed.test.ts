import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import { createElement, type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { tokens } from "../api/tokens";
import { feedUrl, retryDelay, useOrderFeed } from "./useOrderFeed";

describe("feedUrl", () => {
  it("uses wss on https pages and ws on http pages", () => {
    expect(feedUrl({ protocol: "https:", host: "crm.example.com" }, "t")).toBe(
      "wss://crm.example.com/ws/orders/?token=t",
    );
    expect(feedUrl({ protocol: "http:", host: "localhost:5173" }, "t")).toBe(
      "ws://localhost:5173/ws/orders/?token=t",
    );
  });

  it("encodes the token", () => {
    expect(feedUrl({ protocol: "http:", host: "h" }, "a+b/c")).toContain("token=a%2Bb%2Fc");
  });
});

describe("retryDelay", () => {
  it("doubles each attempt and stops at 30 seconds", () => {
    expect([0, 1, 2, 3].map(retryDelay)).toEqual([1000, 2000, 4000, 8000]);
    expect(retryDelay(10)).toBe(30_000);
  });
});

describe("useOrderFeed", () => {
  it("reports offline, not connecting, when there is no access token", () => {
    tokens.clear();
    const socket = vi.fn();
    vi.stubGlobal("WebSocket", socket);
    const client = new QueryClient();
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);

    const { result } = renderHook(() => useOrderFeed(true), { wrapper });

    expect(result.current).toBe("offline");
    expect(socket).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});
