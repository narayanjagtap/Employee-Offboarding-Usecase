import type { OperationResponseEnvelope } from "../types/entra";

export class SimulatorApiError extends Error {
  httpStatus: number;
  envelope?: Partial<OperationResponseEnvelope> & {
    error?: string;
    error_description?: string;
  };
  retryAfter?: string | null;

  constructor(
    message: string,
    httpStatus: number,
    envelope?: Partial<OperationResponseEnvelope> & {
      error?: string;
      error_description?: string;
    },
    retryAfter?: string | null,
  ) {
    super(message);
    this.name = "SimulatorApiError";
    this.httpStatus = httpStatus;
    this.envelope = envelope;
    this.retryAfter = retryAfter;
  }
}

export function getCookieValue(name: string): string | null {
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${escaped}=([^;]+)`));
  return match ? decodeURIComponent(match[1]) : null;
}

export interface RequestOptions extends RequestInit {
  csrfCookieName?: "entra_ui_csrf" | "entra_admin_csrf";
}

export async function apiFetch<T>(url: string, options: RequestOptions = {}): Promise<T> {
  const { csrfCookieName = "entra_ui_csrf", headers: customHeaders, method = "GET", ...rest } = options;
  const headers = new Headers(customHeaders);
  if (rest.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const upperMethod = method.toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(upperMethod)) {
    const csrfVal = getCookieValue(csrfCookieName);
    if (csrfVal && !headers.has("X-CSRF-Token")) {
      headers.set("X-CSRF-Token", csrfVal);
    }
  }

  const res = await fetch(url, {
    ...rest,
    method: upperMethod,
    headers,
    credentials: "same-origin",
  });

  const text = await res.text();
  let parsed: Record<string, unknown> | undefined;
  if (text) {
    try {
      parsed = JSON.parse(text) as Record<string, unknown>;
    } catch {
      parsed = { detail: text };
    }
  }

  if (!res.ok) {
    const detail =
      (parsed?.detail as string | undefined) ||
      (parsed?.error_description as string | undefined) ||
      `HTTP ${res.status}`;
    throw new SimulatorApiError(
      detail,
      res.status,
      parsed as SimulatorApiError["envelope"],
      res.headers.get("Retry-After"),
    );
  }

  return (parsed ?? {}) as T;
}
