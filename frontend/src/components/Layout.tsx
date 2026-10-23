import { useQueryClient } from "@tanstack/react-query";
import { Link, NavLink, Outlet, useNavigate } from "react-router";

import { signOut, useSession } from "../auth/session";
import { useOrderFeed, type FeedState } from "../realtime/useOrderFeed";

const LINKS = [
  { to: "/", label: "Dashboard" },
  { to: "/pipeline", label: "Pipeline" },
  { to: "/customers", label: "Customers" },
  { to: "/products", label: "Products" },
  { to: "/analytics", label: "Analytics" },
];

const FEED_LABELS: Record<FeedState, { text: string; dot: string }> = {
  live: { text: "Live", dot: "bg-emerald-400" },
  connecting: { text: "Connecting", dot: "bg-amber-400" },
  offline: { text: "Offline", dot: "bg-slate-500" },
};

export function Layout() {
  const { data: user } = useSession();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const feed = FEED_LABELS[useOrderFeed(Boolean(user))];

  async function handleSignOut() {
    await signOut(queryClient);
    navigate("/login", { replace: true });
  }

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-slate-900 text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-3">
          <div className="flex items-center gap-6">
            <Link to="/" className="font-semibold">
              CRM
            </Link>
            <nav className="flex gap-4 text-sm">
              {LINKS.map((link) => (
                <NavLink
                  key={link.to}
                  to={link.to}
                  end={link.to === "/"}
                  className={({ isActive }) =>
                    isActive ? "text-white" : "text-slate-400 hover:text-white"
                  }
                >
                  {link.label}
                </NavLink>
              ))}
            </nav>
          </div>
          {user && (
            <div className="flex items-center gap-3 text-sm">
              <span
                className="flex items-center gap-1.5 text-xs text-slate-400"
                title="Order changes from other users appear automatically while live."
              >
                <span className={`h-2 w-2 rounded-full ${feed.dot}`} />
                {feed.text}
              </span>
              <span className="text-slate-300">
                {user.username} <span className="text-slate-500">({user.role})</span>
                {user.organization && (
                  <span className="text-slate-400"> · {user.organization.name}</span>
                )}
              </span>
              <button
                onClick={() => void handleSignOut()}
                className="rounded border border-slate-600 px-3 py-1 hover:bg-slate-800"
              >
                Sign out
              </button>
            </div>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-6">
        {user && !user.organization && (
          <p className="rounded border border-amber-300 bg-amber-50 p-3 text-sm text-amber-800">
            You are not a member of an organization yet, so there is no data to show and you cannot
            add any. Ask an administrator to add you to one.
          </p>
        )}
        <Outlet />
      </main>
    </div>
  );
}
