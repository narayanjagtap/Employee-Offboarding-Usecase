import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { setCsrf, setTenant } from "../api";
import { SupportFloOffboardingCard } from "../pages/Terminations";

const view = {
  exit_id: "exit-2026-482", exit_status: "EFFECTIVE", is_offboarding_request: true,
  employee_id: "EMP-10482", employee_name: "Rahul Mehta", employee_email: "rahul.mehta@example.com",
  personal_email: "rahul.mehta@personal.example", last_working_day: "2026-12-11", notice_period_completed: true,
  manager_id: "EMP-20001", manager_name: "Anita Rao", manager_email: "anita.rao@example.com",
  hr_name: "HR Partner", hr_email: "hr@example.com",
  new_employee_id: "EMP-20002", new_employee_name: "Priya Shah", new_employee_email: "priya.shah@example.com",
  offboarding_status: "COMPLETED", offboarding_ticket_number: "RITM0010003", offboarding_status_updated_at: "2026-12-14T10:00:00+00:00",
  offboarding_note: "All steps done", offboarding_updated_by: "supportflo-ae",
  history: [{ logical_at: "2026-12-10T10:00:00+00:00", actor: "supportflo-ae", from_status: "PENDING", to_status: "IN_PROGRESS", ticket_number: "RITM0010003" },
    { logical_at: "2026-12-14T10:00:00+00:00", actor: "supportflo-ae", from_status: "IN_PROGRESS", to_status: "COMPLETED", ticket_number: "RITM0010003" }],
};

function renderCard(body: unknown, status = 200) {
  const fetchMock = vi.fn(async (_url: string, _init?: RequestInit) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
  vi.stubGlobal("fetch", fetchMock);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><SupportFloOffboardingCard exitId="exit-2026-482" /></QueryClientProvider>);
  return fetchMock;
}

beforeEach(() => { setCsrf(null); setTenant(null); vi.unstubAllGlobals(); });

describe("SupportFlo offboarding card", () => {
  it("shows the status SupportFlo wrote and the data it reads", async () => {
    const f = renderCard(view);
    const card = await screen.findByTestId("supportflo-offboarding");
    expect(f.mock.calls[0][0]).toBe("/api/console/v1/terminations/exit-2026-482/supportflo-offboarding");
    expect(within(card).getByText("SupportFlo offboarding")).toBeInTheDocument();
    expect(screen.getByTestId("supportflo-status")).toHaveTextContent("COMPLETED");
    expect(screen.getByTestId("supportflo-ticket")).toHaveTextContent("RITM0010003");
    expect(screen.getByTestId("supportflo-notice")).toHaveTextContent("Yes");
    expect(card).toHaveTextContent("All steps done");
    expect(card).toHaveTextContent("Anita Rao (EMP-20001)");
    expect(card).toHaveTextContent("Priya Shah (EMP-20002)");
    expect(card).toHaveTextContent("rahul.mehta@personal.example");
    expect(card).toHaveTextContent("hr@example.com");
    expect(card).toHaveTextContent("2026-12-11");
    expect(screen.getByRole("list", { name: "Offboarding status history" }).querySelectorAll("li")).toHaveLength(2);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("explains when the exit is not yet an offboarding request", async () => {
    renderCard({ ...view, exit_status: "PENDING_APPROVAL", is_offboarding_request: false, offboarding_status: "PENDING",
      offboarding_ticket_number: null, offboarding_status_updated_at: null, offboarding_note: null, notice_period_completed: false, history: [] });
    expect(await screen.findByRole("status")).toHaveTextContent("not approved yet");
    expect(screen.getByTestId("supportflo-status")).toHaveTextContent("PENDING");
    expect(screen.getByTestId("supportflo-ticket")).toHaveTextContent("—");
    expect(screen.getByTestId("supportflo-notice")).toHaveTextContent("No");
  });
});
