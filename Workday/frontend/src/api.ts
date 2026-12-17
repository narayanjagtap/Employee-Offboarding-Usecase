// Console API client. Session = HttpOnly cookie (never readable here); CSRF token kept in memory only; no secrets in JS.
export const API_BASE = "/api/console/v1";

export class ApiError extends Error {
  status: number;
  code?: string;
  field?: string;
  requestId?: string;
  constructor(status: number, body: { error?: string; code?: string; errors?: { field?: string }[]; request_id?: string } | null) {
    super(body?.error ?? `Request failed (${status})`);
    this.status = status;
    this.code = body?.code;
    this.field = body?.errors?.[0]?.field;
    this.requestId = body?.request_id;
  }
}

let csrfToken: string | null = null;
let tenantAlias: string | null = null;
export const setCsrf = (t: string | null) => { csrfToken = t; };
export const setTenant = (t: string | null) => { tenantAlias = t; };
export const getTenant = () => tenantAlias;

function newIdempotencyKey(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

type Opts = { method?: string; body?: unknown; form?: FormData; idempotencyKey?: string };

export async function api<T = any>(path: string, opts: Opts = {}): Promise<T> {
  const method = opts.method ?? (opts.body !== undefined || opts.form ? "POST" : "GET");
  const headers: Record<string, string> = { Accept: "application/json" };
  if (tenantAlias) headers["X-WDSim-Tenant"] = tenantAlias;
  if (method !== "GET") {
    if (csrfToken) headers["X-CSRF-Token"] = csrfToken;
    headers["Idempotency-Key"] = opts.idempotencyKey ?? newIdempotencyKey();
  }
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  } else if (method !== "GET") {
    headers["Content-Type"] = "application/json";
    body = "{}";
  }
  const res = await fetch(`${API_BASE}${path}`, { method, headers, body, credentials: "same-origin" });
  const text = await res.text();
  const json = text ? safeJson(text) : null;
  if (!res.ok) throw new ApiError(res.status, json);
  return json as T;
}

function safeJson(t: string) {
  try { return JSON.parse(t); } catch { return { error: t.slice(0, 200) }; }
}

export const fmtInstant = (v?: string | null) => (v ? new Date(v).toISOString().replace(".000Z", "Z").replace("T", " ") : "—");
export const fmtDate = (v?: string | null) => v ?? "—";
