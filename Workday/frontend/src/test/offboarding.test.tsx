import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { setCsrf, setTenant } from "../api";
import { AuthProvider } from "../auth";
import App from "../App";
import { NewTermination, SupportFloOffboardingCard } from "../pages/Terminations";

type Call = { url: string; init: RequestInit };
let calls: Call[] = [];

function mockFetch(routes: [string, () => { status?: number; body: unknown }][]) {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url, init });
    const hit = routes.find(([k]) => url.includes(k));
    const r = hit ? hit[1]() : { status: 404, body: { error: "not found" } };
    return new Response(JSON.stringify(r.body), { status: r.status ?? 200, headers: { "Content-Type": "application/json" } });
  }));
}

const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });

beforeEach(() => { setCsrf(null); setTenant(null); vi.unstubAllGlobals(); });

describe("new termination form", () => {
  const worker = { wid: "w1", display_name: "Hiro Tanaka", worker_id: "EMP-80042", worker_type: "EMPLOYEE", work_email: "h@example.com",
    timezone: "Asia/Kolkata", business_title: "Security Analyst" };
  const reasons = { data: [{ id: "TERM_INVOLUNTARY_MISCONDUCT", name: "Misconduct", category: "INVOLUNTARY", applies_to: "EMPLOYEE",
    exit_type: "TERMINATION", active: true }] };

  function renderForm() {
    mockFetch([["/workers/w1", () => ({ body: worker })], ["/workers?", () => ({ body: { data: [] } })],
      ["/termination-reasons", () => ({ body: reasons })], ["/terminations", () => ({ status: 201, body: { exit_id: "exit-2026-999" } })]]);
    render(<QueryClientProvider client={client()}><MemoryRouter initialEntries={["/terminations/new?worker=w1"]}><NewTermination /></MemoryRouter></QueryClientProvider>);
  }

  it("offers only the risk flags and confidentiality values the backend accepts", async () => {
    renderForm();
    const risk = await screen.findByLabelText("Risk flag");
    expect([...(risk as HTMLSelectElement).options].map((o) => o.value)).toEqual(["STANDARD", "ELEVATED", "HIGH"]);
    const conf = screen.getByLabelText(/^Confidentiality/);
    expect([...(conf as HTMLSelectElement).options].map((o) => o.value)).toEqual(["STANDARD", "RESTRICTED"]);
    expect(screen.queryByRole("option", { name: "High risk" })).toBeNull();
  });

  it("submits the chosen risk flag and confidentiality", async () => {
    renderForm();
    await screen.findByText(/Hiro Tanaka \(EMP-80042\)/);
    const dateInput = document.querySelector('input[type="date"]') as HTMLInputElement;
    await userEvent.type(dateInput, "2026-12-18");
    await screen.findByRole("option", { name: /Misconduct/ });
    await userEvent.selectOptions(screen.getByLabelText("Primary reason"), "TERM_INVOLUNTARY_MISCONDUCT");
    await userEvent.selectOptions(screen.getByLabelText("Risk flag"), "HIGH");
    await userEvent.selectOptions(screen.getByLabelText(/^Confidentiality/), "RESTRICTED");
    await userEvent.click(screen.getByTestId("submit-termination"));
    await waitFor(() => expect(calls.some((c) => c.init.method === "POST")).toBe(true));
    const post = calls.find((c) => c.init.method === "POST")!;
    const body = JSON.parse(String(post.init.body));
    expect(body).toMatchObject({ worker_wid: "w1", risk_flag: "HIGH", confidentiality: "RESTRICTED", primary_reason: "TERM_INVOLUNTARY_MISCONDUCT" });
  });
});

describe("SupportFlo card: verified personal email and exit documents", () => {
  it("shows the verification and the document checklist", async () => {
    mockFetch([["/supportflo-offboarding", () => ({ body: {
      exit_id: "exit-2026-482", exit_status: "APPROVED", is_offboarding_request: true, employee_id: "EMP-10482", employee_name: "Rahul Mehta",
      personal_email: "rahul.mehta@personal.example", personal_email_verified: true, personal_email_verified_at: "2026-12-02T06:30:00Z",
      offboarding_status: "PENDING", history: [],
      exit_documents: [
        { code: "RELIEVING_LETTER", name: "Relieving letter", status: "PENDING", source: "WORKDAY", document_ref: null },
        { code: "BENEFITS_PF_TRANSFER", name: "Benefits / PF transfer form", status: "GENERATED", source: "WORKDAY", document_ref: "DOC-exit-2026-482-BENEFITS_PF_TRANSFER" },
        { code: "FINAL_SETTLEMENT_STATEMENT_REF", name: "Final settlement statement (reference)", status: "PENDING", source: "PAYROLL_SIMULATOR", document_ref: null },
      ] } })]]);
    render(<QueryClientProvider client={client()}><SupportFloOffboardingCard exitId="exit-2026-482" /></QueryClientProvider>);
    await screen.findByTestId("supportflo-offboarding");
    expect(screen.getByTestId("supportflo-personal-verified")).toHaveTextContent("Yes");
    expect(screen.getByTestId("supportflo-personal-verified")).toHaveTextContent("2026-12-02 06:30:00Z");
    const docs = screen.getByRole("list", { name: "Exit documents" });
    expect(docs.querySelectorAll("li")).toHaveLength(3);
    expect(within(docs).getByText("DOC-exit-2026-482-BENEFITS_PF_TRANSFER")).toBeInTheDocument();
    expect(docs).toHaveTextContent("from Payroll");
  });

  it("hides the checklist when there are no documents", async () => {
    mockFetch([["/supportflo-offboarding", () => ({ body: { exit_id: "x", is_offboarding_request: true, personal_email_verified: false,
      offboarding_status: "PENDING", history: [], exit_documents: [] } })]]);
    render(<QueryClientProvider client={client()}><SupportFloOffboardingCard exitId="x" /></QueryClientProvider>);
    await screen.findByTestId("supportflo-offboarding");
    expect(screen.getByTestId("supportflo-personal-verified")).toHaveTextContent("No");
    expect(screen.queryByRole("list", { name: "Exit documents" })).toBeNull();
  });
});

describe("demo clock banner", () => {
  it("shows the logical demo time in the header for a read-only viewer", async () => {
    mockFetch([["/auth/session", () => ({ body: { username: "viewer", display_name: "Viewer", roles: ["VIEWER"], worker_number: null,
      csrf_token: "c", tenants: [{ tenant_alias: "demo-enterprise", display_name: "Demo" }] } })],
    ["/admin/clock", () => ({ body: { mode: "FROZEN", logical_now: "2026-12-11T12:30:00+00:00", changeable: true } })],
    ["/dashboard/summary", () => ({ body: { tenant_alias: "demo-enterprise", workers_total: 1, workers_active: 1, pending_terminations: 0,
      approved_future_terminations: 0, bp_in_progress: 0, events_pending_delivery: 0, imports_running: 0,
      clock: { logical_now: "2026-12-11T12:30:00+00:00", mode: "FROZEN" } } })]]);
    render(<QueryClientProvider client={client()}><MemoryRouter><AuthProvider><App /></AuthProvider></MemoryRouter></QueryClientProvider>);
    const banner = await screen.findByTestId("demo-clock");
    expect(banner).toHaveTextContent("Demo time 2026-12-11 12:30:00Z (frozen)");
    expect(calls.filter((c) => c.url.includes("/admin/clock")).every((c) => !c.init.method || c.init.method === "GET")).toBe(true);
  });
});
