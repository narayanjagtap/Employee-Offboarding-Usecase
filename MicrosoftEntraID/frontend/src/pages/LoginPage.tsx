import { FormEvent, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Lock, Shield } from "lucide-react";
import { SimulatorApiError } from "../api/http";
import { useAuth } from "../context/AuthContext";

export function LoginPage() {
  const { runtimeSession, runtimeLoading, loginRuntime } = useAuth();
  const navigate = useNavigate();

  const [clientId, setClientId] = useState("sf-contoso-client");
  const [clientSecret, setClientSecret] = useState("");
  const [scope, setScope] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!runtimeLoading && runtimeSession) {
    return <Navigate to="/overview" replace />;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await loginRuntime(clientId.trim(), clientSecret, scope.trim() || undefined);
      navigate("/overview", { replace: true });
    } catch (err) {
      if (err instanceof SimulatorApiError) {
        setError(err.envelope?.error_description || err.message);
      } else {
        setError("Authentication failed.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-100">
      <div
        data-testid="simulator-banner"
        className="bg-amber-400 px-4 py-1 text-center text-xs font-semibold text-slate-950"
      >
        SIMULATOR — Microsoft Entra ID Canonical Simulator Portal (Isolated OAuth BFF Session)
      </div>

      <div className="flex flex-1 items-center justify-center p-4">
        <div className="w-full max-w-md rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-2.5 border-b border-slate-100 pb-4">
            <div className="flex h-9 w-9 items-center justify-center rounded bg-sky-700 text-white">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold text-slate-900">Sign in to Entra Simulator</h1>
              <p className="text-xs text-slate-500">
                Synthetic service-client credentials exchanged via server-side HttpOnly BFF session
              </p>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            {error && (
              <div
                data-testid="login-error"
                role="alert"
                className="rounded border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-900"
              >
                {error}
              </div>
            )}

            <div>
              <label htmlFor="client-id" className="block text-xs font-semibold text-slate-700">
                Simulator Client ID
              </label>
              <input
                id="client-id"
                name="client_id"
                type="text"
                required
                autoComplete="username"
                value={clientId}
                onChange={(e) => setClientId(e.target.value)}
                placeholder="sf-contoso-client"
                className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm focus:border-sky-600 focus:outline-none"
              />
              <p className="mt-1 text-[11px] text-slate-500">
                Known seed clients: <code className="font-mono">sf-contoso-client</code> or{" "}
                <code className="font-mono">sf-fabrikam-client</code>
              </p>
            </div>

            <div>
              <label htmlFor="client-secret" className="block text-xs font-semibold text-slate-700">
                Client Secret
              </label>
              <input
                id="client-secret"
                name="client_secret"
                type="password"
                required
                autoComplete="current-password"
                value={clientSecret}
                onChange={(e) => setClientSecret(e.target.value)}
                placeholder="Enter synthetic client secret"
                className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm focus:border-sky-600 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="scope-input" className="block text-xs font-semibold text-slate-700">
                Optional Requested Scopes (space-separated)
              </label>
              <input
                id="scope-input"
                name="scope"
                type="text"
                value={scope}
                onChange={(e) => setScope(e.target.value)}
                placeholder="Leave blank for client's full permitted scopes"
                className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-xs font-mono focus:border-sky-600 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              data-testid="runtime-login-submit"
              className="flex w-full items-center justify-center gap-2 rounded bg-sky-700 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-800 disabled:opacity-50"
            >
              <Lock className="h-4 w-4" />
              <span>{submitting ? "Authenticating..." : "Sign in to Tenant Portal"}</span>
            </button>
          </form>

          <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 text-xs">
            <span className="text-slate-500">Need demo clock, seed, or faults?</span>
            <Link to="/admin" className="font-semibold text-sky-700 hover:underline">
              Demo Admin Console →
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
