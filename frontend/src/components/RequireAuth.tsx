import { Navigate, Outlet } from "react-router";

import { hasStoredSession, useSession } from "../auth/session";
import { ApiError } from "../api/client";

export function RequireAuth() {
  const { data: user, error, isPending } = useSession();

  if (!hasStoredSession()) {
    return <Navigate to="/login" replace />;
  }
  if (isPending) {
    return <p className="p-6 text-sm text-slate-500">Loading…</p>;
  }
  if (error instanceof ApiError && error.status === 401) {
    return <Navigate to="/login" replace />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <Outlet />;
}
