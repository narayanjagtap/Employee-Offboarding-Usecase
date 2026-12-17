"""AutomationEdge REST client (t3.automationedge.com).

authenticate: verified (POST /aeengine/rest/authenticate -> sessionToken, header X-session-token).
execute: verified 14 Dec 2026 (POST /aeengine/rest/execute; 200 with success=false + errorDetails when the workflow is not configured).
execute / status: standard AE engine endpoints; the exact payload is confirmed against the tenant when the AE stage
workflows are imported (build step 3), and is isolated here so nothing else changes.
"""
from __future__ import annotations

import time
from typing import Any

import httpx

from app.config import get_settings


class AEError(Exception):
    pass


class AEClient:
    def __init__(self, transport: httpx.BaseTransport | None = None):
        self.s = get_settings()
        self.c = httpx.Client(base_url=self.s.ae_url, timeout=30.0, transport=transport)
        self._token: str | None = None
        self._token_at = 0.0

    def _auth(self) -> str:
        if self._token and time.time() - self._token_at < 20 * 60:
            return self._token
        if not self.s.ae_configured:
            raise AEError("AutomationEdge credentials are not configured (AE_USERNAME / AE_PASSWORD in .env).")
        r = self.c.post("/aeengine/rest/authenticate", data={"username": self.s.ae_user, "password": self.s.ae_password})
        if r.status_code != 200 or "sessionToken" not in r.text:
            raise AEError(f"AE authentication failed (HTTP {r.status_code}).")
        self._token, self._token_at = r.json()["sessionToken"], time.time()
        return self._token

    def _h(self) -> dict:
        return {"X-session-token": self._auth()}

    def status(self) -> dict:
        """Health for the Control Centre: auth works and the agent state."""
        out: dict[str, Any] = {"configured": self.s.ae_configured, "url": self.s.ae_url, "org": self.s.ae_org}
        if not self.s.ae_configured:
            return out
        try:
            r = self.c.get(f"/aeengine/rest/{self.s.ae_org}/monitoring/agents", headers=self._h())
            out["authenticated"] = True
            agents = r.json() if r.status_code == 200 else []
            items = agents if isinstance(agents, list) else agents.get("data", agents.get("agents", []))
            out["agents"] = [{"name": a.get("agentName") or a.get("name"), "state": a.get("agentState") or a.get("state")}
                             for a in items if isinstance(a, dict)]
        except (AEError, httpx.HTTPError) as e:
            out["authenticated"], out["error"] = False, str(e)
        return out

    def execute(self, workflow: str, params: dict[str, Any], source: str = "SupportFlo Orchestrator") -> str:
        body = {"orgCode": self.s.ae_org, "workflowName": workflow, "userId": self.s.ae_user, "source": source,
                "responseMailSubject": None,
                "params": [{"name": k, "value": "" if v is None else str(v), "type": "String"} for k, v in params.items()]}
        r = self.c.post("/aeengine/rest/execute", json=body, headers=self._h())
        if r.status_code not in (200, 201, 202):
            raise AEError(f"AE execute {workflow} failed: HTTP {r.status_code} {r.text[:300]}")
        b = r.json()
        if b.get("success") is False:  # verified: unknown workflow -> 200 {success:false, responseCode, errorDetails}
            raise AEError(f"AE execute {workflow} rejected: {b.get('responseCode')} {b.get('errorDetails') or ''}".strip())
        rid = b.get("automationRequestId") or b.get("requestId") or b.get("id")
        if rid is None:
            raise AEError(f"AE execute {workflow}: no request id in response {str(b)[:200]}")
        return str(rid)

    def request_status(self, request_id: str) -> dict:
        r = self.c.get(f"/aeengine/rest/workflowinstances/{request_id}", headers=self._h())
        if r.status_code != 200:
            raise AEError(f"AE status {request_id}: HTTP {r.status_code}")
        return r.json()
