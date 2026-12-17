"""Deterministic fault injection (SupportFlo design section 14.5). Never visible to runtime clients as configuration."""
from datetime import datetime

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import new_session
from app.core.errors import DomainError
from app.models import FaultInjectionLog, FaultRule

SURFACES = ["REST_NATIVE", "SOAP", "CANONICAL", "WEBHOOK", "OUTBOX", "IMPORT_ITEM", "ANY"]
MODES = ["HTTP_429", "HTTP_500", "HTTP_503", "HTTP_504", "SOAP_FAULT_SERVER", "SOAP_THROTTLE_500", "PERMISSION_DENIED",
         "TIMEOUT_BEFORE_COMMIT", "TIMEOUT_AFTER_COMMIT", "SUCCESS_NO_MUTATION", "MALFORMED_RESPONSE", "SERVICE_UNAVAILABLE",
         "WEBHOOK_DROP", "WEBHOOK_DUPLICATE", "EVENT_DELAY", "IMPORT_ITEM_VALIDATION_ERROR", "IMPORT_ITEM_SYSTEMIC_ERROR"]
PRE_MODES = {"HTTP_429", "HTTP_500", "HTTP_503", "HTTP_504", "SOAP_FAULT_SERVER", "SOAP_THROTTLE_500", "PERMISSION_DENIED",
             "TIMEOUT_BEFORE_COMMIT", "SERVICE_UNAVAILABLE"}


WINDOW_PARAMS = ("active_from_logical", "active_until_logical")


def parse_window_instant(value) -> datetime:
    """Optional rule params active_from_logical / active_until_logical: ISO-8601 instants with a UTC offset,
    compared with the tenant's logical (scenario) clock - e.g. 'Workday outage at T0' (T17)."""
    d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("offset required")
    return d


def _has_window(rule: FaultRule) -> bool:
    return any((rule.params or {}).get(k) for k in WINDOW_PARAMS)


def _in_window(rule: FaultRule, logical_at: datetime | None) -> bool:
    params = rule.params or {}
    if not _has_window(rule):
        return True
    if logical_at is None:
        return False
    try:
        start = parse_window_instant(params["active_from_logical"]) if params.get("active_from_logical") else None
        end = parse_window_instant(params["active_until_logical"]) if params.get("active_until_logical") else None
    except (ValueError, TypeError):
        return False  # a malformed window never fires (validated on create/update)
    if start is not None and logical_at < start:
        return False
    if end is not None and logical_at >= end:
        return False
    return True


def _matches(rule: FaultRule, target: dict, logical_at: datetime | None = None) -> bool:
    for k, v in (rule.target_match or {}).items():
        if str(target.get(k)) != str(v):
            return False
    return _in_window(rule, logical_at)


def evaluate_raw(db_unused, tenant_id: int, surface: str, operation: str, target: dict, request_id: str = "-",
                 logical_at: datetime | None = None) -> FaultRule | None:
    """Count matches and decide whether a rule fires. Uses its own transaction so counters survive caller rollbacks."""
    if not get_settings().allow_faults and get_settings().production_like:
        return None
    s = new_session()
    try:
        rules = list(s.execute(select(FaultRule).where(FaultRule.tenant_id == tenant_id, FaultRule.enabled,
                                                       FaultRule.surface.in_([surface, "ANY"]),
                                                       FaultRule.operation.in_([operation, "*"]))
                               .order_by(FaultRule.id).with_for_update()).scalars())
        fired = None
        if logical_at is None and any(_has_window(r) for r in rules):
            from app.services import clock
            logical_at = clock.now(s, tenant_id)
        for r in rules:
            if not _matches(r, target, logical_at):
                continue  # outside its logical-time window a rule is not counted either
            r.match_count += 1
            if fired is None and (r.every or r.match_count == (r.occurrence or 1)):
                r.fired_count += 1
                fired = r
                if logical_at is None:
                    from app.services import clock
                    logical_at = clock.now(s, tenant_id)
                s.add(FaultInjectionLog(tenant_id=tenant_id, rule_id=r.id, request_id=request_id, operation=operation, mode=r.mode,
                                        logical_at=logical_at))
        s.commit()
        if fired is not None:
            s.expunge(fired)
        return fired
    finally:
        s.close()


def evaluate(ctx, surface: str, operation: str, target: dict) -> FaultRule | None:
    if getattr(ctx, "surface", None) == "SYSTEM":
        # Scenario seed/reset replays fixture history inside the transaction that is deleting this tenant's rules; injected
        # faults never apply there (and locking those rows from a second session would wait on that transaction forever).
        return None
    return evaluate_raw(None, ctx.tenant_id, surface, operation, target, ctx.request_id, ctx.now())


def raise_pre(rule: FaultRule | None, soap: bool = False) -> None:
    """Raise the error for request-time fault modes (before any mutation)."""
    if rule is None or rule.mode not in PRE_MODES:
        return
    m = rule.mode
    if m == "TIMEOUT_BEFORE_COMMIT":
        import time
        time.sleep(min(int(rule.params.get("delay_ms", 0)), 30000) / 1000)
        raise DomainError("SIM-FAULT-TIMEOUT", "Gateway timeout (injected; no change was made).", 504, kind="unavailable")
    if m == "HTTP_429":
        raise DomainError("SIM-FAULT-RATE-LIMIT", "Too many requests (injected).", 429, kind="rate",
                          headers={"Retry-After": str(rule.params.get("retry_after", 5))})
    if m in ("HTTP_503", "SERVICE_UNAVAILABLE"):
        raise DomainError("SIM-FAULT-UNAVAILABLE", "Service unavailable (injected).", 503, kind="unavailable",
                          headers={"Retry-After": str(rule.params.get("retry_after", 5))})
    if m == "HTTP_504":
        raise DomainError("SIM-FAULT-TIMEOUT", "Gateway timeout (injected; no change was made).", 504, kind="unavailable")
    if m == "PERMISSION_DENIED":
        raise DomainError("SIM-FAULT-PERMISSION-DENIED", "Permission denied (injected).", 403, kind="permission")
    if m in ("SOAP_FAULT_SERVER", "SOAP_THROTTLE_500", "HTTP_500"):
        raise DomainError("SIM-FAULT-SERVER", "Internal server error (injected)." if m != "SOAP_THROTTLE_500"
                          else "Request rate exceeded; retry later (injected throttling).", 500, kind="processing")
