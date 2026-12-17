"""HTTP clients for the five simulators and the real ServiceNow instance.

Every call returns (status, json). Transient errors (429/502/503/504, connection) are retried with backoff and
honour Retry-After. Secrets are never put into exceptions or events.
"""
from __future__ import annotations

import time
import uuid
from typing import Any

import httpx

from app.config import get_settings

TRANSIENT = {429, 502, 503, 504}


class CallError(Exception):
    def __init__(self, system: str, method: str, path: str, status: int | None, body: Any):
        self.system, self.method, self.path, self.status, self.body = system, method, path, status, body
        code = body.get("message_code") or body.get("error_code") or body.get("code") or body.get("ErrorCode") if isinstance(body, dict) else None
        detail = body.get("detail") or body.get("message") or body.get("ErrorMessage") if isinstance(body, dict) else None
        if isinstance(detail, (dict, list)):
            detail = str(detail)[:300]
        super().__init__(f"{system} {method} {path} -> {status} {code or ''} {detail or (str(body)[:300] if body else '')}".strip())

    @property
    def code(self) -> str | None:
        b = self.body if isinstance(self.body, dict) else {}
        err = b.get("error") if isinstance(b.get("error"), dict) else {}
        return b.get("message_code") or b.get("result_code") or b.get("error_code") or b.get("reason_code") or b.get("code") or b.get("ErrorCode") or err.get("code")


class Http:
    def __init__(self, system: str, base: str, headers: dict | None = None, auth: tuple | None = None, retries: int = 3,
                 transport: httpx.BaseTransport | None = None):
        self.system = system
        self.c = httpx.Client(base_url=base, headers=headers or {}, auth=auth, timeout=20.0, transport=transport)
        self.retries = retries
        self.attempts_log: list[dict] = []

    def call(self, method: str, path: str, *, ok: tuple = (200, 201, 202, 204), **kw) -> tuple[int, Any]:
        last: CallError | None = None
        for attempt in range(1, self.retries + 1):
            try:
                r = self.c.request(method, path, **kw)
            except httpx.HTTPError as e:
                last = CallError(self.system, method, path, None, {"detail": type(e).__name__})
                self.attempts_log.append({"path": path, "attempt": attempt, "status": None})
                time.sleep(min(2 ** attempt * 0.25, 2))
                continue
            try:
                body = r.json() if r.content else {}
            except ValueError:
                body = {"text": r.text[:500]}
            if r.status_code in ok:
                return r.status_code, body
            last = CallError(self.system, method, path, r.status_code, body)
            if r.status_code in TRANSIENT and attempt < self.retries:
                self.attempts_log.append({"path": path, "attempt": attempt, "status": r.status_code})
                ra = r.headers.get("Retry-After")
                time.sleep(min(float(ra) if ra and ra.replace(".", "").isdigit() else 0.5 * attempt, 3))
                continue
            raise last
        raise last  # type: ignore[misc]


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


class Systems:
    """Factory for the system clients. Tests can replace `transport` to run against in-process fakes."""

    def __init__(self, transport: httpx.BaseTransport | None = None):
        s = get_settings()
        self.s = s
        t = transport
        self.workday = Http("Workday", s.workday_url, _bearer(s.sim_token), transport=t)
        self.entra = Http("Entra ID", s.entra_url, _bearer(s.sim_token), transport=t)
        self.m365 = Http("M365/Purview", s.m365_url, _bearer(s.sim_token), transport=t)
        self.intune = Http("Intune", s.intune_url, _bearer(s.sim_token), transport=t)
        self.payroll = Http("Payroll", s.payroll_url, _bearer(s.sim_token), transport=t)
        self.ad = Http("Active Directory", s.ad_url, _bearer(s.sim_token), transport=t) if s.ad_url else None
        # PVWA REST takes the session token as the raw Authorization value (no "Bearer" prefix)
        self.cyberark = Http("CyberArk", s.cyberark_url, {"Authorization": s.sim_token}, transport=t) if s.cyberark_url else None
        self.sn = ServiceNow(transport=t) if s.sn_configured or t else None
        self._payroll_tokens: dict[str, str] = {}

    # ---------- Workday
    def workday_requests(self, status: str = "pending", employee_id: str | None = None) -> list[dict]:
        params = {"status": status}
        if employee_id:
            params["employee_id"] = employee_id
        return self.workday.call("GET", "/v1/workday/offboarding-requests", params=params)[1]["data"]

    def workday_set_status(self, exit_id: str, employment_id: str, status: str, ticket: str | None, note: str) -> dict:
        return self.workday.call("PUT", f"/v1/workday/exits/{exit_id}/offboarding-status",
                                 json={"employment_id": employment_id, "status": status, "ticket_number": ticket, "note": note},
                                 headers={"Idempotency-Key": uuid.uuid4().hex})[1]

    # ---------- Payroll (some calls need a specific OAuth client, e.g. the Workday HR feed)
    def payroll_client_token(self, client_id: str, secret: str) -> str:
        if client_id not in self._payroll_tokens:
            _, b = self.payroll.call("POST", "/v1/oauth/token", data={"grant_type": "client_credentials"},
                                     auth=(client_id, secret), headers={"Authorization": ""})
            self._payroll_tokens[client_id] = b["access_token"]
        return self._payroll_tokens[client_id]


class ServiceNow(Http):
    """Real ServiceNow Table API. Records created by the demo are tagged correlation_display=SF-DEMO."""

    TAG = "SF-DEMO"

    def __init__(self, transport: httpx.BaseTransport | None = None):
        s = get_settings()
        super().__init__("ServiceNow", s.sn_url or "https://servicenow.invalid", {"Accept": "application/json"},
                         (s.sn_user, s.sn_password), retries=3, transport=transport)
        self.table = s.sn_table

    def q(self, table: str, query: str, fields: str | None = None, limit: int = 50) -> list[dict]:
        p = {"sysparm_query": query, "sysparm_limit": limit, "sysparm_display_value": "false"}
        if fields:
            p["sysparm_fields"] = fields
        return self.call("GET", f"/api/now/table/{table}", params=p)[1]["result"]

    def create(self, table: str, data: dict) -> dict:
        return self.call("POST", f"/api/now/table/{table}", json=data)[1]["result"]

    def patch(self, table: str, sys_id: str, data: dict) -> dict:
        return self.call("PATCH", f"/api/now/table/{table}/{sys_id}", json=data)[1]["result"]

    def get(self, table: str, sys_id: str) -> dict:
        return self.call("GET", f"/api/now/table/{table}/{sys_id}")[1]["result"]

    def user_by_email(self, email: str) -> dict | None:
        r = self.q("sys_user", f"email={email}", "sys_id,user_name,name,email", 1)
        return r[0] if r else None

    # ticket helpers
    def open_ticket_for(self, correlation_id: str) -> dict | None:
        r = self.q(self.table, f"correlation_id={correlation_id}^active=true", "sys_id,number,state,correlation_id", 1)
        return r[0] if r else None

    def work_note(self, sys_id: str, note: str) -> dict:
        return self.patch(self.table, sys_id, {"work_notes": note})

    def create_ticket(self, short: str, description: str, correlation_id: str, requested_for: str | None, note: str) -> dict:
        """sc_req_item (default): parent sc_request + RITM, so the manager approval is allowed by the instance's ACLs."""
        common = {"short_description": short, "description": description, "correlation_id": correlation_id,
                  "correlation_display": self.TAG}
        if self.table == "incident":
            data = {**common, "category": "inquiry", "impact": "2", "urgency": "2", "work_notes": note}
            if requested_for:
                data["caller_id"] = requested_for
            return self.create("incident", data)
        req = self.create("sc_request", {**common, **({"requested_for": requested_for} if requested_for else {})})
        item = self.q("sc_cat_item", f"name={OFFBOARDING_ITEM}", "sys_id", 1)
        data = {**common, "request": req["sys_id"], "state": "1", "work_notes": note,
                **({"requested_for": requested_for} if requested_for else {}), **({"cat_item": item[0]["sys_id"]} if item else {})}
        return self.create(self.table, data)

    def close_ticket(self, sys_id: str, notes: str) -> dict:
        if self.table == "incident":
            return self.patch("incident", sys_id, {"state": "7", "close_code": "Workaround provided", "close_notes": notes})
        t = self.patch(self.table, sys_id, {"state": "3", "work_notes": f"[SupportFlo] {notes}"})  # 3 = Closed Complete
        if t.get("request"):
            rid = t["request"]["value"] if isinstance(t["request"], dict) else t["request"]
            try:
                self.patch("sc_request", rid, {"request_state": "closed_complete", "state": "3"})
            except CallError:
                pass
        return t


OFFBOARDING_ITEM = "Employee Offboarding (SupportFlo Demo)"
