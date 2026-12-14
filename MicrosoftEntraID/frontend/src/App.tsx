import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { LoadingSkeleton } from "./components/FeedbackPanels";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AdminConsolePage } from "./pages/AdminConsolePage";
import { AdminLoginPage } from "./pages/AdminLoginPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { AuthMethodsPage } from "./pages/AuthMethodsPage";
import { LoginPage } from "./pages/LoginPage";
import { OperationsPage } from "./pages/OperationsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { RolesPage } from "./pages/RolesPage";
import { SessionsPage } from "./pages/SessionsPage";
import { SignInsPage } from "./pages/SignInsPage";
import { UserDetailPage } from "./pages/UserDetailPage";
import { UsersPage } from "./pages/UsersPage";

function RequireRuntimeAuth({ children }: { children: React.ReactNode }) {
  const { runtimeSession, runtimeLoading } = useAuth();
  if (runtimeLoading) {
    return (
      <div className="p-6">
        <LoadingSkeleton rows={4} />
      </div>
    );
  }
  if (!runtimeSession) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function RequireAdminAuth({ children }: { children: React.ReactNode }) {
  const { adminSession, adminLoading } = useAuth();
  if (adminLoading) {
    return (
      <div className="p-6">
        <LoadingSkeleton rows={4} />
      </div>
    );
  }
  if (!adminSession) {
    return <Navigate to="/admin/login" replace />;
  }
  return <>{children}</>;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/admin/login" element={<AdminLoginPage />} />
      <Route
        path="/admin"
        element={
          <RequireAdminAuth>
            <AdminConsolePage />
          </RequireAdminAuth>
        }
      />

      <Route
        path="/"
        element={
          <RequireRuntimeAuth>
            <AppShell />
          </RequireRuntimeAuth>
        }
      >
        <Route index element={<Navigate to="/overview" replace />} />
        <Route path="overview" element={<OverviewPage />} />
        <Route path="users" element={<UsersPage />} />
        <Route path="users/:accountId" element={<UserDetailPage />} />
        <Route path="roles" element={<RolesPage />} />
        <Route path="authentication-methods" element={<AuthMethodsPage />} />
        <Route path="sessions" element={<SessionsPage />} />
        <Route path="audit-logs" element={<AuditLogsPage />} />
        <Route path="sign-in-activity" element={<SignInsPage />} />
        <Route path="operations" element={<OperationsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/overview" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter basename="/ui">
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
