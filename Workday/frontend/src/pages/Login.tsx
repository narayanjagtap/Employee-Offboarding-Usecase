import { useState, type FormEvent } from "react";
import { useAuth } from "../auth";
import { Button, ErrorBox, Field, inputCls } from "../components/ui";

export default function Login() {
  const { login } = useAuth();
  const [username, setU] = useState("");
  const [password, setP] = useState("");
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try { await login(username.trim(), password); } catch (x) { setErr(x); setP(""); } finally { setBusy(false); }
  };
  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-lg border border-slate-200 bg-white p-6 shadow-sm" aria-labelledby="login-title">
        <div>
          <h1 id="login-title" className="text-xl font-semibold text-brand-dark">Workday Simulator</h1>
          <p className="text-sm text-ink-soft">Console sign-in. Synthetic data only — this is not Workday.</p>
        </div>
        <ErrorBox error={err} />
        <Field label="Username"><input className={inputCls} name="username" autoComplete="username" value={username} onChange={(e) => setU(e.target.value)} required /></Field>
        <Field label="Password"><input className={inputCls} name="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setP(e.target.value)} required /></Field>
        <Button type="submit" disabled={busy || !username || !password} testId="sign-in">{busy ? "Signing in…" : "Sign in"}</Button>
      </form>
    </main>
  );
}
