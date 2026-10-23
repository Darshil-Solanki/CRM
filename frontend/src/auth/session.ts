import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "../api/client";
import { queryKeys, useCurrentUser } from "../api/queries";
import { tokens } from "../api/tokens";
import type { Me } from "../api/types";

export function hasStoredSession(): boolean {
  return tokens.refresh() !== null;
}

export function useSession() {
  return useCurrentUser(hasStoredSession());
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (credentials: { username: string; password: string }) => {
      const pair = await apiFetch<{ access: string; refresh: string }>("/auth/token/", {
        method: "POST",
        body: JSON.stringify(credentials),
      });
      tokens.save(pair.access, pair.refresh);
      return queryClient.fetchQuery({
        queryKey: queryKeys.me,
        queryFn: () => apiFetch<Me>("/auth/me/"),
      });
    },
  });
}

// Revokes the refresh token on the server so a copied token stops working, then
// forgets the session locally. Local sign-out happens even if the request fails.
export async function signOut(queryClient: ReturnType<typeof useQueryClient>): Promise<void> {
  const refresh = tokens.refresh();
  if (refresh) {
    await apiFetch("/auth/token/blacklist/", {
      method: "POST",
      body: JSON.stringify({ refresh }),
    }).catch(() => undefined);
  }
  tokens.clear();
  queryClient.clear();
}
