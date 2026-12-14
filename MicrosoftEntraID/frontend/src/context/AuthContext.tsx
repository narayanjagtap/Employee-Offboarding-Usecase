import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { entraApi } from "../api/client";
import type { AdminSessionInfo, RuntimeSessionInfo } from "../types/entra";

interface AuthContextValue {
  runtimeSession: RuntimeSessionInfo | null;
  runtimeLoading: boolean;
  adminSession: AdminSessionInfo | null;
  adminLoading: boolean;
  refreshRuntimeSession: () => Promise<RuntimeSessionInfo | null>;
  refreshAdminSession: () => Promise<AdminSessionInfo | null>;
  loginRuntime: (clientId: string, clientSecret: string, scope?: string) => Promise<RuntimeSessionInfo>;
  logoutRuntime: () => Promise<void>;
  loginAdmin: (adminApiKey: string) => Promise<AdminSessionInfo>;
  logoutAdmin: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [runtimeSession, setRuntimeSession] = useState<RuntimeSessionInfo | null>(null);
  const [runtimeLoading, setRuntimeLoading] = useState(true);
  const [adminSession, setAdminSession] = useState<AdminSessionInfo | null>(null);
  const [adminLoading, setAdminLoading] = useState(true);

  const refreshRuntimeSession = useCallback(async () => {
    try {
      const s = await entraApi.getRuntimeSession();
      setRuntimeSession(s);
      return s;
    } catch {
      setRuntimeSession(null);
      return null;
    } finally {
      setRuntimeLoading(false);
    }
  }, []);

  const refreshAdminSession = useCallback(async () => {
    try {
      const s = await entraApi.getAdminSession();
      setAdminSession(s);
      return s;
    } catch {
      setAdminSession(null);
      return null;
    } finally {
      setAdminLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshRuntimeSession();
    void refreshAdminSession();
  }, [refreshRuntimeSession, refreshAdminSession]);

  const loginRuntime = useCallback(
    async (clientId: string, clientSecret: string, scope?: string) => {
      const s = await entraApi.loginRuntime({
        client_id: clientId,
        client_secret: clientSecret,
        ...(scope ? { scope } : {}),
      });
      setRuntimeSession(s);
      return s;
    },
    [],
  );

  const logoutRuntime = useCallback(async () => {
    try {
      await entraApi.logoutRuntime();
    } finally {
      setRuntimeSession(null);
    }
  }, []);

  const loginAdmin = useCallback(async (adminApiKey: string) => {
    const s = await entraApi.loginAdmin(adminApiKey);
    setAdminSession(s);
    return s;
  }, []);

  const logoutAdmin = useCallback(async () => {
    try {
      await entraApi.logoutAdmin();
    } finally {
      setAdminSession(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        runtimeSession,
        runtimeLoading,
        adminSession,
        adminLoading,
        refreshRuntimeSession,
        refreshAdminSession,
        loginRuntime,
        logoutRuntime,
        loginAdmin,
        logoutAdmin,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
