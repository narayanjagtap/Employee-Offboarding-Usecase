// Typed client for the orchestrator's Control Centre API (/api/*). Same origin in production, proxied in dev.

export type Tracks = Record<"continuity" | "security" | "devices" | "identity" | "pam" | "finance" | "closure", string>;

export interface Run {
  run_id: string; case_id: string; stage: string; workflow: string; executor: string;
  status: "RUNNING" | "COMPLETED" | "HALTED" | "FAILED"; outcome: string | null; started_at: string; ended_at: string | null;
  ae_request_id: string | null;
}
export interface Hitl {
  task_id: string; case_id: string; checkpoint: number; title: string; role: string; reviewer_email: string;
  status: "PENDING" | "APPROVED" | "REJECTED"; payload: Record<string, unknown>; decision_by: string | null;
  comment: string | null; created_at: string; decided_at: string | null; resume_stage: string | null;
  /** where the approval is decided (ServiceNow sc_task + approval), reported by AutomationEdge */
  external_ref?: { system?: string; task_number?: string; task_sys_id?: string; approval_sys_id?: string; approver?: string; url?: string } | null;
  case?: { employee_id?: string; employee_name?: string; ticket_number?: string };
}
export interface Ev {
  id: number; ts: string; case_id: string | null; run_id: string | null; workflow: string | null; stage: string | null;
  step: string | null; system: string | null; hitl_stage: string | null; status: string; detail: string | null;
  error: string | null; employee_id: string | null; ticket_number: string | null; data: unknown;
  link?: UiLink | null;
}
export interface UiLink { label: string; url: string }
export interface CaseLink { system: string; label: string; url: string }
export interface Portal { name: string; url: string; login: string; shows: string }
export interface Email {
  id: number; ts: string; case_id: string | null; template: string | null; sender: string; recipients: string[];
  cc: string[]; subject: string; body: string;
}
export interface Case {
  case_id: string; employee_id: string; employee_name: string; exit_id: string; status: string; phase: string;
  executor: string; ticket_number: string | null; ticket_sys_id: string | null; context: Record<string, unknown>;
  tracks: Tracks; created_at: string; updated_at: string; runs: Run[]; hitl: Hitl[];
}
export interface CaseDetail extends Case { events: Ev[]; emails: Email[]; links?: CaseLink[] }
export interface Meta {
  stages: Record<string, { workflow: string; title: string; steps: string }>;
  hitl: Record<string, { title: string; role: string; resume: string }>;
  gating_mode: string; default_executor: string; executors: string[]; servicenow_url: string; ticket_table: string;
  execution_engine?: string; monitoring_only?: boolean;
  portals?: Portal[];
}
export interface SystemHealth { name: string; url: string; ok: boolean; status: number | string }
export interface WorkdayRequest {
  exit_id: string; employee_id: string; employee_name: string; exit_status: string; department: string;
  last_working_day: string; notice_period_completed: boolean; manager_name: string; new_employee_name: string;
  offboarding_status: string;
}

async function call<T>(path: string, init?: RequestInit & { json?: unknown }): Promise<T> {
  const opts: RequestInit = { ...init };
  if (init?.json !== undefined) {
    opts.method = opts.method || "POST";
    opts.headers = { "Content-Type": "application/json" };
    opts.body = JSON.stringify(init.json);
  }
  const r = await fetch(path, opts);
  const text = await r.text();
  const data = text ? JSON.parse(text) : {};
  if (!r.ok) throw new Error(data.error || data.detail || `${r.status} ${r.statusText}`);
  return data as T;
}

export const api = {
  meta: () => call<Meta>("/api/meta"),
  systems: () => call<{ systems: SystemHealth[] }>("/api/systems"),
  automationedge: () => call<Record<string, unknown>>("/api/automationedge"),
  cases: () => call<{ cases: Case[] }>("/api/cases"),
  case: (id: string) => call<CaseDetail>(`/api/cases/${encodeURIComponent(id)}`),
  events: (after = 0, case_id?: string) =>
    call<{ events: Ev[] }>(`/api/events?after=${after}&limit=400${case_id ? `&case_id=${encodeURIComponent(case_id)}` : ""}`),
  hitl: (status = "PENDING") => call<{ tasks: Hitl[] }>(`/api/hitl?status=${status}`),
  emails: (case_id?: string) => call<{ emails: Email[] }>(`/api/emails${case_id ? `?case_id=${encodeURIComponent(case_id)}` : ""}`),
};

// Prompt steps 1-12 -> stage, plus the HITL checkpoint that follows a step.
export const STEP_MAP: { step: number | string; label: string; stage: string; hitlAfter?: number; workflow: 1 | 2 }[] = [
  { step: 1, label: "Fetch offboarding request", stage: "W1_S1_Intake_Ticket", workflow: 1 },
  { step: 2, label: "Notice period filter", stage: "W1_S1_Intake_Ticket", workflow: 1 },
  { step: 3, label: "Create ServiceNow ticket", stage: "W1_S1_Intake_Ticket", hitlAfter: 1, workflow: 1 },
  { step: 4, label: "Fetch ticket details", stage: "W1_S2_KT_Initiation", workflow: 1 },
  { step: 5, label: "KT initiation email", stage: "W1_S2_KT_Initiation", hitlAfter: 2, workflow: 1 },
  { step: 6, label: "Manager KT approval request", stage: "W1_S3_KT_Approval_Request", workflow: 1 },
  { step: 7, label: "KT approval check", stage: "W2_S2_KT_Check", workflow: 2 },
  { step: 8, label: "Revoke access (Entra, M365, Purview, Intune, CyberArk)", stage: "W2_S1_Security_Containment", workflow: 2 },
  { step: "8b", label: "CyberArk shared credential consumers", stage: "W2_S1b_PAM_Credentials", hitlAfter: 5, workflow: 2 },
  { step: "8c", label: "CyberArk rotation & verification", stage: "W2_S1c_PAM_Rotate", workflow: 2 },
  { step: 9, label: "Device handover check", stage: "W2_S3_Device_Handover", hitlAfter: 3, workflow: 2 },
  { step: 10, label: "On-prem AD deactivation", stage: "W2_S4_Identity_Final", hitlAfter: 4, workflow: 2 },
  { step: 11, label: "Final settlement payment", stage: "W2_S5_Settlement", workflow: 2 },
  { step: 12, label: "Close ticket & complete", stage: "W2_S6_Close", workflow: 2 },
];

export function latestRuns(runs: Run[]): Record<string, Run> {
  const out: Record<string, Run> = {};
  for (const r of runs) out[r.stage] = r;
  return out;
}

export function fmtTime(ts: string | null | undefined): string {
  if (!ts) return "";
  const d = new Date(ts);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
}

export function fmtDateTime(ts: string | null | undefined): string {
  if (!ts) return "";
  const d = new Date(ts);
  return `${d.toLocaleDateString([], { day: "2-digit", month: "short" })} ${fmtTime(ts)}`;
}
