"""Shared helpers: identifiers, principals, JSON and the audit trail."""

import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.logging import correlation_id_var
from app.models import AuditEvent

SYNTHETIC_NOTICE = ("SIMULATOR DATA: all people, amounts and references are synthetic or externally supplied test "
                    "values. No payroll is calculated and no payment is executed.")


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def dumps(value: Any) -> str:
    return json.dumps(value, default=str, sort_keys=True)


def loads(value: str | None, default: Any = None) -> Any:
    if not value:
        return default
    return json.loads(value)


@dataclass
class Principal:
    tenant_id: str
    tenant_slug: str
    actor_id: str  # client_id, reviewer_id or "sim-admin"
    actor_type: str  # CLIENT | REVIEWER | ADMIN | SYSTEM
    scopes: set[str] = field(default_factory=set)
    source_code: str | None = None
    reviewer_id: str | None = None

    def has(self, scope: str) -> bool:
        return scope in self.scopes


def system_principal(tenant_id: str, tenant_slug: str = "") -> Principal:
    return Principal(tenant_id, tenant_slug, "simulator", "SYSTEM", set())


def audit(db: Session, *, tenant_id: str | None, actor: str, actor_type: str, action: str,
          case_ref: str | None = None, target_ref: str | None = None, prev_state: str | None = None,
          new_state: str | None = None, result: str = "SUCCESS", error_code: str | None = None,
          detail: dict[str, Any] | None = None) -> AuditEvent:
    seq = (db.execute(select(func.max(AuditEvent.seq))).scalar() or 0) + 1
    detail = dict(detail or {})
    sf_case = None
    if case_ref:  # carry the SupportFlo case id on every case-linked audit row (filterable column + detail)
        from app.models import ClearanceCase
        case = db.get(ClearanceCase, case_ref)
        sf_case = case.supportflo_case_id if case is not None else None
        if sf_case and "supportflo_case_id" not in detail:
            detail["supportflo_case_id"] = sf_case
    ev = AuditEvent(id=new_id("AUD"), seq=seq, tenant_id=tenant_id, actor=actor, actor_type=actor_type,
                    action=action, case_ref=case_ref, target_ref=target_ref, prev_state=prev_state,
                    new_state=new_state, correlation_id=correlation_id_var.get("-"), result=result,
                    error_code=error_code, detail_json=dumps(detail), created_at=clock.now(),
                    supportflo_case_id=sf_case)
    db.add(ev)
    db.flush()
    return ev


def audit_p(db: Session, p: Principal, action: str, **kw: Any) -> AuditEvent:
    return audit(db, tenant_id=p.tenant_id, actor=p.actor_id, actor_type=p.actor_type, action=action, **kw)
