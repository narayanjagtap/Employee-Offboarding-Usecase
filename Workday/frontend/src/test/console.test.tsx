import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { api, ApiError, setCsrf, setTenant } from "../api";
import { AuthProvider } from "../auth";
import App from "../App";
import { Badge, SecretOnce } from "../components/ui";

type Call = { url: string; init: RequestInit };
let calls: Call[] = [];

function mockFetch(routes: Record<string, (init: RequestInit) => { status?: number; body: unknown }>) {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url, init });
    const key = Object.keys(routes).find((k) => url.includes(k));
    const r = key ? routes[key](init) : { status: 404, body: { error: "not found" } };
    return new Response(JSON.stringify(r.body), { status: r.status ?? 200, headers: { "Content-Type": "application/json" } });
  }));
}

const session = (roles: string[]) => ({ username: "u", display_name: "Test User", roles, worker_number: null, csrf_token: "csrf-abc",
  tenants: [{ tenant_alias: "demo-enterprise", display_name: "Demo" }] });

function renderApp(path = "/") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter></QueryClientProvider>);
}

beforeEach(() => { setCsrf(null); setTenant(null); vi.unstubAllGlobals(); });

describe("api client", () => {
  it("sends CSRF, tenant and a fresh Idempotency-Key on mutations, none on GET", async () => {
    mockFetch({ "/x": () => ({ body: { ok: true } }) });
    setCsrf("tok-1"); setTenant("demo-enterprise");
    await api("/x");
    await api("/x", { body: { a: 1 } });
    await api("/x", { body: { a: 1 } });
    const [get, post1, post2] = calls.map((c) => c.init.headers as Record<string, string>);
    expect(get["X-CSRF-Token"]).toBeUndefined();
    expect(get["Idempotency-Key"]).toBeUndefined();
    expect(post1["X-CSRF-Token"]).toBe("tok-1");
    expect(post1["X-WDSim-Tenant"]).toBe("demo-enterprise");
    expect(post1["Idempotency-Key"]).toBeTruthy();
    expect(post1["Idempotency-Key"]).not.toBe(post2["Idempotency-Key"]);
    expect(calls[0].url).toBe("/api/console/v1/x");
    expect(calls[1].init.credentials).toBe("same-origin");
  });

  it("raises ApiError with code and request id", async () => {
    mockFetch({ "/bad": () => ({ status: 409, body: { error: "Conflict", code: "SIM-CONFLICT-STALE", request_id: "req-wd-1", errors: [{ field: "x" }] } }) });
    await expect(api("/bad")).rejects.toMatchObject({ status: 409, code: "SIM-CONFLICT-STALE", requestId: "req-wd-1", field: "x" });
    expect(new ApiError(500, null).message).toContain("500");
  });

  it("never targets runtime, QA or admin-key surfaces", async () => {
    mockFetch({ "/workers": () => ({ body: {} }) });
    await api("/workers");
    expect(calls.every((c) => c.url.startsWith("/api/console/"))).toBe(true);
  });
});

describe("login", () => {
  it("shows the login form when there is no session and an error on bad credentials", async () => {
    mockFetch({
      "/auth/session": () => ({ status: 401, body: { error: "Sign in required.", code: "SIM-UNAUTHENTICATED" } }),
      "/auth/login": () => ({ status: 401, body: { error: "Invalid username or password.", code: "SIM-UNAUTHENTICATED" } }),
    });
    renderApp();
    await userEvent.type(await screen.findByLabelText("Username"), "viewer");
    await userEvent.type(screen.getByLabelText("Password"), "wrong");
    await userEvent.click(screen.getByTestId("sign-in"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid username or password.");
    expect((screen.getByLabelText("Password") as HTMLInputElement).value).toBe("");
  });
});

describe("role-based navigation", () => {
  it("viewer sees no admin, audit or termination navigation", async () => {
    mockFetch({ "/auth/session": () => ({ body: session(["VIEWER"]) }), "/dashboard/summary": () => ({ body: dash }) });
    renderApp();
    await screen.findByTestId("current-user");
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(nav).toHaveTextContent("Workers");
    expect(nav).not.toHaveTextContent("Audit log");
    expect(nav).not.toHaveTextContent("Terminations");
    expect(nav).not.toHaveTextContent("Clients & ISUs");
  });

  it("auditor sees the audit log; HR admin sees terminations and tasks", async () => {
    mockFetch({ "/auth/session": () => ({ body: session(["AUDITOR", "HR_ADMIN"]) }), "/dashboard/summary": () => ({ body: dash }) });
    renderApp();
    await screen.findByTestId("current-user");
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(nav).toHaveTextContent("Audit log");
    expect(nav).toHaveTextContent("Terminations");
    expect(nav).toHaveTextContent("My tasks");
    await waitFor(() => expect(screen.getByTestId("tile-Pending terminations")).toHaveTextContent("2"));
  });
});

describe("components", () => {
  it("SecretOnce masks until revealed and calls onDone", async () => {
    const done = vi.fn();
    render(<SecretOnce label="Client secret" value="synthetic-secret-value" onDone={done} />);
    expect(screen.getByTestId("secret-value")).not.toHaveTextContent("synthetic-secret-value");
    await userEvent.click(screen.getByText("Reveal"));
    expect(screen.getByTestId("secret-value")).toHaveTextContent("synthetic-secret-value");
    await userEvent.click(screen.getByText("I have stored it"));
    expect(done).toHaveBeenCalled();
  });

  it("Badge humanises statuses", () => {
    render(<Badge value="PENDING_APPROVAL" />);
    expect(screen.getByText("PENDING APPROVAL")).toBeInTheDocument();
  });
});

const dash = { tenant_alias: "demo-enterprise", workers_total: 16, workers_active: 15, pending_terminations: 2, approved_future_terminations: 1,
  bp_in_progress: 2, events_pending_delivery: 0, imports_running: 0, clock: { logical_now: "2026-12-09T09:00:00+00:00", mode: "FROZEN" } };
