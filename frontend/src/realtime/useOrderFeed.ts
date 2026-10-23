import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { sharedRefresh } from "../api/client";
import { invalidateOrders } from "../api/queries";
import { tokens } from "../api/tokens";
import type { OrderEvent } from "../api/types";

export type FeedState = "connecting" | "live" | "offline";

const MAX_RETRY_DELAY_MS = 30_000;

export function feedUrl(location: Pick<Location, "protocol" | "host">, token: string): string {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  return `${scheme}://${location.host}/ws/orders/?token=${encodeURIComponent(token)}`;
}

// Delay before reconnect attempt `attempt` (0-based): 1s, 2s, 4s… capped at 30s.
export function retryDelay(attempt: number): number {
  return Math.min(MAX_RETRY_DELAY_MS, 1000 * 2 ** attempt);
}

/**
 * Keeps a WebSocket open to the server's order feed while signed in. Each event
 * refreshes the order, dashboard and analytics queries, so changes made by other
 * users appear without reloading. Reconnects with backoff; a connection that is
 * refused before opening usually means the access token expired, so the token is
 * refreshed first.
 */
export function useOrderFeed(enabled: boolean): FeedState {
  const queryClient = useQueryClient();
  const [state, setState] = useState<FeedState>("connecting");

  useEffect(() => {
    if (!enabled) return;

    let socket: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let attempt = 0;
    let stopped = false;

    function connect() {
      const token = tokens.access();
      if (!token) {
        // No access token to connect with (for example, storage was cleared).
        setState("offline");
        return;
      }
      let opened = false;
      socket = new WebSocket(feedUrl(window.location, token));

      socket.onopen = () => {
        opened = true;
        attempt = 0;
        setState("live");
      };
      socket.onmessage = (message: MessageEvent<string>) => {
        const event = JSON.parse(message.data) as OrderEvent;
        if (event.event.startsWith("order.")) {
          void invalidateOrders(queryClient);
        }
      };
      socket.onclose = async () => {
        if (stopped) return;
        setState("offline");
        // A network error during refresh means the server is unreachable: keep retrying.
        if (!opened && !(await sharedRefresh().catch(() => true))) {
          // The session is gone; the next API call will send the user to sign in.
          return;
        }
        if (stopped) return;
        retryTimer = setTimeout(() => {
          setState("connecting");
          connect();
        }, retryDelay(attempt));
        attempt += 1;
      };
    }

    connect();

    return () => {
      stopped = true;
      clearTimeout(retryTimer);
      socket?.close();
    };
  }, [enabled, queryClient]);

  return enabled ? state : "offline";
}
