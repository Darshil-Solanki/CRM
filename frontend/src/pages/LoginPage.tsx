import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";

import { useLogin } from "../auth/session";
import { ErrorMessage, buttonClass, inputClass } from "../components/ui";

export function LoginPage() {
  const login = useLogin();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    login.mutate({ username, password }, { onSuccess: () => navigate("/", { replace: true }) });
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 p-4">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm space-y-4 rounded-lg bg-white p-6 shadow-sm ring-1 ring-slate-200"
      >
        <h1 className="text-lg font-semibold text-slate-800">Sign in to CRM</h1>
        <label className="block space-y-1 text-sm">
          <span className="text-slate-700">Username</span>
          <input
            className={inputClass}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            required
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span className="text-slate-700">Password</span>
          <input
            className={inputClass}
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        <ErrorMessage error={login.error} />
        <button className={`${buttonClass} w-full`} disabled={login.isPending} type="submit">
          {login.isPending ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </div>
  );
}
