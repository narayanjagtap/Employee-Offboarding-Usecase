import { FormEvent, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { ShieldAlert, Terminal } from "lucide-react";
import { SimulatorApiError } from "../api/http";
import { useAuth } from "../context/AuthContext";

export function AdminLoginPage() {
  const { adminSession, adminLoading, loginAdmin } = useAuth();
  const navigate = useNavigate();

  const [apiKey, setApiKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!adminLoading && adminSession) {
    return <Navigate to="/admin" replace />;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await loginAdmin(apiKey.trim());
      navigate("/admin", { replace: true });
    } catch (err) {
      if (err instanceof SimulatorApiError) {
        setError(err.message);
      } else {
        setError("Admin authentication failed.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-900 text-slate-100">
      <div
        data-testid="admin-banner"
        className="bg-rose-700 px-4 py-1 text-center text-xs font-semibold text-white"
      >
        SIMULATOR DEMO ADMIN CONSOLE — RESTRICTED CONTROL PLANE (SEPARATE FROM RUNTIME & QA ORACLE)
      </div>

      <div className="flex flex-1 items-center justify-center p-4">
        <div className="w-full max-w-md rounded-lg border border-slate-700 bg-slate-800 p-6 shadow-xl">
          <div className="flex items-center gap-3 border-b border-slate-700 pb-4">
            <div className="flex h-9 w-9 items-center justify-center rounded bg-rose-700 text-white">
              <Terminal className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold text-white">Demo Scenario Admin Login</h1>
              <p className="text-xs text-slate-300">
                Server-side verification only; Admin key is never stored in browser storage
              </p>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            {error && (
              <div
                data-testid="admin-login-error"
                role="alert"
                className="flex items-center gap-2 rounded border border-rose-500 bg-rose-950/60 px-3 py-2 text-xs text-rose-200"
              >
                <ShieldAlert className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div>
              <label htmlFor="admin-api-key" className="block text-xs font-semibold text-slate-200">
                Admin Control Plane Key (`ENTRA_ADMIN_API_KEY`)
              </label>
              <input
                id="admin-api-key"
                name="admin_api_key"
                type="password"
                required
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="Enter Admin API key"
                className="mt-1 w-full rounded border border-slate-600 bg-slate-900 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              data-testid="admin-login-submit"
              className="w-full rounded bg-rose-700 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-600 disabled:opacity-50"
            >
              {submitting ? "Verifying..." : "Unlock Admin Control Plane"}
            </button>
          </form>

          <div className="mt-5 flex items-center justify-between border-t border-slate-700 pt-4 text-xs text-slate-400">
            <span>Runtime connector session cannot access this plane.</span>
            <Link to="/overview" className="font-semibold text-sky-400 hover:underline">
              ← Runtime Portal
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
