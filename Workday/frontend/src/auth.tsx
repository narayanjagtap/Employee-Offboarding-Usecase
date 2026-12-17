import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, setCsrf, setTenant } from "./api";

export type Session = {
  username: string;
  display_name: string;
  roles: string[];
  worker_number: string | null;
  csrf_token: string;
  tenants: { tenant_alias: string; display_name: string }[];
};

type AuthState = {
  session: Session | null;
  loading: boolean;
  tenant: string | null;
  login: (u: string, p: string) => Promise<void>;
  logout: () => Promise<void>;
  chooseTenant: (t: string) => void;
  hasRole: (...r: string[]) => boolean;
};

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [tenant, setTenantState] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const apply = useCallback((s: Session | null) => {
    setSession(s);
    setCsrf(s?.csrf_token ?? null);
    const t = s?.tenants[0]?.tenant_alias ?? null;
    setTenant(t);
    setTenantState(t);
  }, []);

  useEffect(() => {
    api<Session>("/auth/session").then(apply).catch(() => apply(null)).finally(() => setLoading(false));
  }, [apply]);

  const login = async (username: string, password: string) => apply(await api<Session>("/auth/login", { body: { username, password } }));
  const logout = async () => {
    try { await api("/auth/logout", { method: "POST" }); } finally { apply(null); }
  };
  const chooseTenant = (t: string) => { setTenant(t); setTenantState(t); };
  const hasRole = (...r: string[]) => !!session && r.some((x) => session.roles.includes(x));
  return <Ctx.Provider value={{ session, loading, tenant, login, logout, chooseTenant, hasRole }}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useAuth outside AuthProvider");
  return c;
}
