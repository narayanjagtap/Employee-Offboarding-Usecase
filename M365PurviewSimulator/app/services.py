"""Domain behaviour: discovery, preservation (async), transfer, delegation, licences, holds."""
from __future__ import annotations

import re
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.config import get_settings
from app.core import (
    PERSISTENT_MODES, SimError, audit, check_fault, raise_for_http_fault, raise_if_timeout_after_mutation,
)
from app.db import (
    AuditEvent, Fault, Hold, License, Operation, Resource, RetentionPolicy, Worker, as_utc, iso, now,
)

settings = get_settings()
DESTRUCTIVE_BLOCKING_KINDS = {"MAILBOX", "ONEDRIVE"}
RESOURCE_KINDS = {"MAILBOX", "ONEDRIVE", "TEAM", "SHAREPOINT_SITE", "M365_GROUP", "CALENDAR_EVENT"}
CASE_ID_RE = re.compile(r"^(OFF-\d{3,}-[A-Za-z0-9]{2,})(?=-|$)")

# Real-product behaviour, quoted in responses and audit so the demo explains itself.
LICENCE_HOLD_EXPLANATION = ("Exchange Online returns an error when a licence is removed from a mailbox under hold: "
                            "it cannot disconnect a mailbox whose content must be retained, so the licence is kept "
                            "until the hold is released.")
ORGANIZER_LIMITATION = ("Exchange Online cannot change a meeting's organiser. Future meetings the user organises are "
                        "cancelled (Remove-CalendarEvents -CancelOrganizedMeetings); the successor must create a new "
                        "series.")
CALENDAR_HOLD_NOTE = ("Cancelling meetings does not purge held content: under a legal hold the cancelled items stay "
                      "in the mailbox's Recoverable Items and remain discoverable.")
HOLD_STATUS_WAIT = ("Purview hold status could not be confirmed (freshness {f}). Destructive actions must WAIT "
                    "(design §10.2); non-destructive containment may proceed.")
TAM = " (response lost: injected TIMEOUT_AFTER_MUTATION)"
NOMUT = " (injected SUCCESS_NO_MUTATION: nothing changed)"


def _fault_note(mode: str | None) -> str:
    return NOMUT if mode == "SUCCESS_NO_MUTATION" else TAM if mode == "TIMEOUT_AFTER_MUTATION" else ""


# ---------------- hold status freshness / scoping ----------------

def hold_status_mode(db: Session, worker_id: str) -> str:
    """LIVE, or UNKNOWN / STALE while a persistent get_holds fault rule is configured for this worker (or all)."""
    modes = {f.mode for f in db.query(Fault).filter(Fault.operation == "get_holds",
                                                     Fault.mode.in_(PERSISTENT_MODES)).all()
             if not f.target_id or f.target_id == worker_id}
    if "HOLD_STATUS_UNKNOWN" in modes:
        return "UNKNOWN"
    return "STALE" if "HOLD_STATUS_STALE" in modes else "LIVE"


def active_holds_covering(db: Session, worker_id: str, kind: str) -> list[Hold]:
    return [h for h in db.query(Hold).filter(Hold.worker_id == worker_id, Hold.active.is_(True)).all()
            if kind in (h.scope or [])]


def policies_covering(db: Session, kind: str) -> list[RetentionPolicy]:
    return [p for p in db.query(RetentionPolicy).order_by(RetentionPolicy.policy_id).all() if kind in (p.scope or [])]


def ser_policy(p: RetentionPolicy, resources: list[Resource]) -> dict:
    return {"policy_id": p.policy_id, "name": p.name, "scope": list(p.scope or []), "retain_days": p.retain_days,
            "applies_to_resource_ids": [r.resource_id for r in resources if r.kind in (p.scope or [])]}


def parse_data_scope(data_scope: str | None) -> set[str] | None:
    if not data_scope or data_scope.strip().upper() == "ALL":
        return None
    kinds = {k.strip().upper() for k in data_scope.split(",") if k.strip()}
    bad = sorted(kinds - RESOURCE_KINDS)
    if bad:
        raise SimError(400, "VALIDATION_ERROR", f"Unknown data_scope {bad}; use ALL or a comma list of "
                                                f"{sorted(RESOURCE_KINDS)}")
    return kinds


# ---------------- audit context (who / why / correlation) ----------------

def case_id_from(*values: str | None) -> str | None:
    """Derive the SupportFlo case id (OFF-xxxxx-xxxx) from an Idempotency-Key or execution id."""
    for v in values:
        m = CASE_ID_RE.match(v or "")
        if m:
            return m.group(1)
    return None


def correlation(idempotency_key: str | None = None, execution_id: str | None = None) -> dict:
    corr = {"idempotency_key": idempotency_key or None, "execution_id": execution_id or None,
            "case_id": case_id_from(idempotency_key, execution_id)}
    return {k: v for k, v in corr.items() if v}


def _name(db: Session, worker_id: str | None) -> str:
    w = db.get(Worker, worker_id or "")
    return w.display_name if w else (worker_id or "nobody")


def _names(db: Session, ids) -> str:
    ids = list(ids or [])
    return ", ".join(_name(db, i) for i in ids) if ids else "none"


def _audit(db: Session, actor: str, action: str, target_id: str, outcome: str, rid: str, *, worker_id: str,
           summary: str, corr: dict | None, before=None, after=None, **extra) -> None:
    """Audit with a human-readable summary, before/after and correlation, all inside the JSON detail."""
    detail = {**extra, "summary": summary, "worker_id": worker_id, "correlation": corr or {}}
    if before is not None or after is not None:
        detail["before"], detail["after"] = before, after
    audit(db, actor, action, target_id, outcome, rid, detail)


# ---------------- serialisers ----------------

def ser_worker(w: Worker) -> dict:
    return {"worker_id": w.worker_id, "display_name": w.display_name, "upn": w.upn,
            "department": w.department, "status": w.status}


def ser_resource(r: Resource) -> dict:
    return {"resource_id": r.resource_id, "kind": r.kind, "name": r.name, "worker_id": r.worker_id,
            "owners": list(r.owners or []), "criticality": r.criticality,
            "preservation_state": r.preservation_state, "attributes": dict(r.attributes or {}),
            "updated_at": iso(r.updated_at)}


def ser_license(lic: License) -> dict:
    return {"assignment_id": lic.assignment_id, "worker_id": lic.worker_id, "sku": lic.sku, "state": lic.state,
            "monthly_cost_usd": lic.monthly_cost_usd, "updated_at": iso(lic.updated_at)}


def ser_hold(h: Hold) -> dict:
    return {"hold_id": h.hold_id, "case_name": h.case_name, "worker_id": h.worker_id, "scope": list(h.scope),
            "active": h.active, "legal_ref": h.legal_ref, "created_at": iso(h.created_at)}


def ser_operation(op: Operation) -> dict:
    return {"operation_id": op.operation_id, "op_type": op.op_type, "target_id": op.target_id,
            "worker_id": op.worker_id, "state": op.state, "execution_id": op.execution_id,
            "created_at": iso(op.created_at), "completed_at": iso(op.completed_at), "result": op.result or {}}


# ---------------- lookups ----------------

def get_worker(db: Session, worker_id: str) -> Worker:
    w = db.get(Worker, worker_id)
    if not w:
        raise SimError(404, "NOT_FOUND", f"Worker {worker_id} is not known to this tenant")
    return w


def get_resource(db: Session, resource_id: str) -> Resource:
    advance_operations(db)
    r = db.get(Resource, resource_id)
    if not r:
        raise SimError(404, "NOT_FOUND", f"Resource {resource_id} not found")
    return r


def check_expected_worker(r: Resource, expected_worker_id: str | None) -> None:
    if not expected_worker_id:
        raise SimError(400, "VALIDATION_ERROR", "expected_worker_id is required for write operations")
    if r.worker_id != expected_worker_id:
        raise SimError(409, "CONFLICT", "Target does not belong to the expected worker",
                       {"reason": "IDENTITY_MISMATCH"})


# ---------------- async operations ----------------

def advance_operations(db: Session) -> None:
    """Complete any due async operations. Called lazily on reads so state follows the scenario clock."""
    current = now(db)
    due = db.query(Operation).filter(Operation.state.in_(["ACCEPTED", "RUNNING"])).all()
    for op in due:
        if as_utc(op.complete_at) > current:
            if op.state == "ACCEPTED":
                op.state = "RUNNING"
            continue
        op.state, op.completed_at = "COMPLETED", current
        resource = db.get(Resource, op.target_id)
        policy_ref = (op.result or {}).get("policy_ref") or "default retention"
        before = resource.preservation_state if resource else None
        if op.op_type == "preserve" and resource:
            if op.fault_mode == "SUCCESS_NO_MUTATION":
                resource.preservation_state = "NONE"  # reports success, nothing actually preserved
            else:
                resource.preservation_state = "VERIFIED"
                resource.updated_at = current
            op.result = {"message_code": "PRESERVATION_COMPLETED", "policy_ref": (op.result or {}).get("policy_ref")}
        after = resource.preservation_state if resource else None
        if op.fault_mode == "SUCCESS_NO_MUTATION":
            summary = (f"Operation reported COMPLETED but preservation {policy_ref} was NOT applied "
                       f"(injected SUCCESS_NO_MUTATION): {before} -> {after}")
        else:
            summary = f"Preservation {policy_ref} applied: {before} -> {after}"
        requested = _find_request_audit(db, op.operation_id)
        audit(db, "system", f"OPERATION_{op.op_type.upper()}_COMPLETED", op.target_id, op.state,
              detail={"operation_id": op.operation_id, "summary": summary, "worker_id": op.worker_id,
                      "before": before, "after": after,
                      "correlation": (requested.detail or {}).get("correlation") if requested
                      else correlation(None, op.execution_id),
                      "requested_by": requested.actor if requested else None})
    db.flush()


def _find_request_audit(db: Session, operation_id: str) -> AuditEvent | None:
    for e in db.query(AuditEvent).filter(AuditEvent.action == "PRESERVE_REQUESTED").all():
        if (e.detail or {}).get("operation_id") == operation_id:
            return e
    return None


def get_operation(db: Session, operation_id: str) -> Operation:
    advance_operations(db)
    op = db.get(Operation, operation_id)
    if not op:
        raise SimError(404, "NOT_FOUND", f"Operation {operation_id} not found")
    return op


# ---------------- discovery ----------------

def footprint(db: Session, worker_id: str) -> dict:
    advance_operations(db)
    w = get_worker(db, worker_id)
    resources = db.query(Resource).filter(Resource.worker_id == worker_id).order_by(Resource.resource_id).all()
    owned_elsewhere = [r for r in db.query(Resource).filter(Resource.worker_id != worker_id).all()
                       if worker_id in (r.owners or [])]
    licenses = db.query(License).filter(License.worker_id == worker_id).all()
    delegated_to = [r for r in db.query(Resource).filter(Resource.kind == "MAILBOX").all()
                    if any(d.get("worker_id") == worker_id for d in (r.attributes or {}).get("delegates", []))]
    return {
        "worker": ser_worker(w),
        "coverage": "COMPLETE",
        "resources": [ser_resource(r) for r in resources + owned_elsewhere],
        "licenses": [ser_license(x) for x in licenses],
        "delegated_access_to": [r.resource_id for r in delegated_to],
        "counts": {"resources": len(resources) + len(owned_elsewhere),
                   "sole_owned": sum(1 for r in resources if r.owners == [worker_id]),
                   "licenses_assigned": sum(1 for x in licenses if x.state == "ASSIGNED"),
                   "meetings_organized_active": sum(
                       1 for r in resources if r.kind == "CALENDAR_EVENT"
                       and (r.attributes or {}).get("organizer") == worker_id
                       and (r.attributes or {}).get("state") != "CANCELLED"),
                   "groups_owned": sum(1 for r in resources if r.kind == "M365_GROUP" and worker_id in (r.owners or [])),
                   "onedrive_documents": sum(len((r.attributes or {}).get("documents", []))
                                             for r in resources if r.kind == "ONEDRIVE")},
        "observed_at": iso(now(db)),
    }


# ---------------- preservation ----------------

def preserve(db: Session, resource_id: str, expected_worker_id: str | None, policy_ref: str | None,
             execution_id: str | None, rid: str, *, actor: str = "runtime",
             corr: dict | None = None) -> tuple[int, dict]:
    r = get_resource(db, resource_id)
    check_expected_worker(r, expected_worker_id)
    if r.kind not in DESTRUCTIVE_BLOCKING_KINDS:
        raise SimError(400, "VALIDATION_ERROR", f"Preservation is not supported for {r.kind}")
    mode = check_fault(db, "preserve", resource_id)
    raise_for_http_fault(mode)
    if r.preservation_state == "VERIFIED":
        _audit(db, actor, "PRESERVE_REQUESTED", resource_id, "ALREADY_IN_DESIRED_STATE", rid,
               worker_id=r.worker_id, corr=corr, summary=f"No change: {r.name} is already preserved (VERIFIED)")
        return 200, {"result_code": "ALREADY_IN_DESIRED_STATE", "resource_id": resource_id,
                     "preservation_state": r.preservation_state, "request_id": rid}
    existing = db.query(Operation).filter(Operation.op_type == "preserve", Operation.target_id == resource_id,
                                          Operation.state.in_(["ACCEPTED", "RUNNING"])).first()
    if existing:
        return 202, {"result_code": "ACCEPTED", "operation_id": existing.operation_id, "status": existing.state,
                     "request_id": rid}
    delay = settings.preserve_seconds * (10 if mode == "DELAY" else 1)
    op = Operation(operation_id=f"m365-op-{uuid.uuid4().hex[:8]}", op_type="preserve", target_id=resource_id,
                   worker_id=r.worker_id, state="ACCEPTED", fault_mode=mode, execution_id=execution_id,
                   created_at=now(db), complete_at=now(db) + timedelta(seconds=delay),
                   result={"policy_ref": policy_ref or ""})
    db.add(op)
    before = r.preservation_state
    r.preservation_state = "PRESERVING"
    _audit(db, actor, "PRESERVE_REQUESTED", resource_id, "ACCEPTED", rid, worker_id=r.worker_id, corr=corr,
           summary=f"Preservation {policy_ref or 'default retention'} requested for {r.name} "
                   f"(async {op.operation_id}): {before} -> PRESERVING{_fault_note(mode) if mode == 'TIMEOUT_AFTER_MUTATION' else ''}",
           before=before, after="PRESERVING", operation_id=op.operation_id, policy_ref=policy_ref or "")
    raise_if_timeout_after_mutation(mode)
    return 202, {"result_code": "ACCEPTED", "operation_id": op.operation_id, "status": "ACCEPTED",
                 "message_code": "COMMAND_ACCEPTED", "request_id": rid}


def preservation_status(db: Session, worker_id: str) -> dict:
    advance_operations(db)
    get_worker(db, worker_id)
    rows = db.query(Resource).filter(Resource.worker_id == worker_id,
                                     Resource.kind.in_(DESTRUCTIVE_BLOCKING_KINDS)).order_by(Resource.resource_id).all()
    items = [_preservation_item(db, r) for r in rows]
    return {"worker_id": worker_id, "resources": items,
            "all_verified": bool(items) and all(i["preservation_state"] == "VERIFIED" for i in items),
            "preserved": [i for i in items if i["preservation_state"] == "VERIFIED"],
            "observed_at": iso(now(db))}


def _preservation_item(db: Session, r: Resource) -> dict:
    """Evidence for one resource: last completed preserve operation, its policy, and the holds / retention
    policies that also keep the content."""
    op = (db.query(Operation).filter(Operation.op_type == "preserve", Operation.target_id == r.resource_id,
                                     Operation.state == "COMPLETED")
          .order_by(Operation.completed_at.desc()).first())
    verified = r.preservation_state == "VERIFIED" and op is not None
    policy_ref = None
    if op is not None:
        policy_ref = (op.result or {}).get("policy_ref")
        if not policy_ref:
            req = _find_request_audit(db, op.operation_id)
            policy_ref = ((req.detail or {}).get("policy_ref") if req else None) or None
    return {"resource_id": r.resource_id, "kind": r.kind, "preservation_state": r.preservation_state,
            "policy_ref": policy_ref if verified else None,
            "operation_id": op.operation_id if verified else None,
            "verified_at": iso(op.completed_at) if verified else None,
            "hold_ids": [h.hold_id for h in active_holds_covering(db, r.worker_id, r.kind)],
            "retention_policy_ids": [p.policy_id for p in policies_covering(db, r.kind)]}


# ---------------- ownership transfer ----------------

def transfer(db: Session, resource_id: str, body: dict, rid: str, *, actor: str = "runtime",
             corr: dict | None = None) -> dict:
    r = get_resource(db, resource_id)
    check_expected_worker(r, body.get("expected_worker_id"))
    successor = body.get("successor_worker_id")
    if not body.get("approval_ref"):
        raise SimError(400, "VALIDATION_ERROR", "approval_ref is required for an ownership transfer")
    succ = db.get(Worker, successor or "")
    if not succ or succ.status != "ACTIVE":
        raise SimError(409, "CONFLICT", "Successor is not an active worker", {"reason": "INVALID_SUCCESSOR"})
    if successor == r.worker_id:
        raise SimError(400, "VALIDATION_ERROR", "Successor must differ from the departing worker")
    if r.kind == "CALENDAR_EVENT":
        raise SimError(400, "VALIDATION_ERROR", ORGANIZER_LIMITATION, {"reason": "ORGANIZER_CHANGE_NOT_SUPPORTED"})
    if body.get("document_ids") is not None:
        return _share_documents(db, r, body, rid, actor=actor, corr=corr)
    mode = check_fault(db, "transfer", resource_id)
    raise_for_http_fault(mode)
    departing = r.worker_id
    approval = body.get("approval_ref")
    nomut = _fault_note(mode)
    if r.kind == "ONEDRIVE":
        attrs = dict(r.attributes or {})
        before = list(attrs.get("shared_with", []))
        if successor in before:
            _audit(db, actor, "OWNERSHIP_TRANSFERRED", resource_id, "ALREADY_IN_DESIRED_STATE", rid,
                   worker_id=departing, corr=corr, approval_ref=approval,
                   summary=f"No change: {r.name} is already shared with {_name(db, successor)}")
            return {"result_code": "ALREADY_IN_DESIRED_STATE", "resource": ser_resource(r), "request_id": rid}
        if mode != "SUCCESS_NO_MUTATION":
            attrs["shared_with"] = attrs.get("shared_with", []) + [successor]
            r.attributes = attrs
            flag_modified(r, "attributes")
        after = list((r.attributes or {}).get("shared_with", []))
        summary = (f"OneDrive business files handed over: shared with {_names(db, before)} -> "
                   f"{_names(db, after)} (owner {_name(db, departing)} kept for retention){nomut}")
    else:
        before = list(r.owners or [])
        if successor in r.owners and departing not in r.owners:
            _audit(db, actor, "OWNERSHIP_TRANSFERRED", resource_id, "ALREADY_IN_DESIRED_STATE", rid,
                   worker_id=departing, corr=corr, approval_ref=approval,
                   summary=f"No change: {_name(db, successor)} already owns {r.name}")
            return {"result_code": "ALREADY_IN_DESIRED_STATE", "resource": ser_resource(r), "request_id": rid}
        if mode != "SUCCESS_NO_MUTATION":
            owners = [o for o in r.owners if o != departing]
            if successor not in owners:
                owners.append(successor)
            r.owners = owners
            flag_modified(r, "owners")
        after = list(r.owners or [])
        label = "Owner" if len(before) == 1 and len(after) == 1 else "Owners"
        summary = f"{label} {_names(db, before)} -> {_names(db, after)} on {r.name}{nomut}"
    r.updated_at = now(db)
    _audit(db, actor, "OWNERSHIP_TRANSFERRED", resource_id, "COMPLETED", rid, worker_id=departing, corr=corr,
           summary=f"{summary} (approval {approval})", before=before, after=after,
           **{"from": departing, "to": successor, "approval_ref": approval})
    raise_if_timeout_after_mutation(mode)
    return {"result_code": "COMPLETED", "resource": ser_resource(r), "request_id": rid}


def _share_documents(db: Session, r: Resource, body: dict, rid: str, *, actor: str, corr: dict | None) -> dict:
    """Scoped OneDrive handover: share only the listed items with the successor. The owner is kept (retention).
    Items tagged PERSONAL are refused."""
    if r.kind != "ONEDRIVE":
        raise SimError(400, "VALIDATION_ERROR", "document_ids applies to OneDrive only")
    ids = body.get("document_ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        raise SimError(400, "VALIDATION_ERROR", "document_ids must be a non-empty list of document ids")
    ids = list(dict.fromkeys(ids))
    successor, approval, departing = body.get("successor_worker_id"), body.get("approval_ref"), r.worker_id
    docs = {d["document_id"]: d for d in (r.attributes or {}).get("documents", [])}
    unknown = [i for i in ids if i not in docs]
    if unknown:
        raise SimError(404, "NOT_FOUND", f"Document(s) not found in {r.name}: {', '.join(unknown)}",
                       {"document_ids": unknown})
    personal = [i for i in ids if docs[i].get("tag") == "PERSONAL"]
    if personal:
        names = ", ".join(docs[i]["name"] for i in personal)
        _audit(db, actor, "DOCUMENT_SHARE_BLOCKED", r.resource_id, "POLICY_BLOCKED", rid, worker_id=departing,
               corr=corr, approval_ref=approval, reason="PERSONAL_CONTENT", document_ids=personal,
               summary=f"Share refused: PERSONAL_CONTENT ({names}) is not handed over to {_name(db, successor)}; "
                       f"nothing shared")
        raise SimError(409, "POLICY_BLOCKED", "Personal items are never shared with a successor; nothing was shared",
                       {"reason": "PERSONAL_CONTENT", "document_ids": personal})
    mode = check_fault(db, "transfer", r.resource_id)
    raise_for_http_fault(mode)
    pending = [i for i in ids if successor not in docs[i].get("shared_with", [])]
    if not pending:
        _audit(db, actor, "DOCUMENTS_SHARED", r.resource_id, "ALREADY_IN_DESIRED_STATE", rid, worker_id=departing,
               corr=corr, approval_ref=approval, document_ids=ids,
               summary=f"No change: {len(ids)} document(s) already shared with {_name(db, successor)}")
        return {"result_code": "ALREADY_IN_DESIRED_STATE", "shared_document_ids": [], "resource": ser_resource(r),
                "request_id": rid}
    before = {i: list(docs[i].get("shared_with", [])) for i in ids}
    if mode != "SUCCESS_NO_MUTATION":
        attrs = dict(r.attributes or {})
        attrs["documents"] = [
            {**d, "shared_with": list(d.get("shared_with", [])) + [successor]} if d["document_id"] in pending
            else dict(d) for d in attrs.get("documents", [])]
        r.attributes = attrs
        flag_modified(r, "attributes")
        r.updated_at = now(db)
    cur = {d["document_id"]: d for d in (r.attributes or {}).get("documents", [])}
    after = {i: list(cur[i].get("shared_with", [])) for i in ids}
    names = ", ".join(docs[i]["name"] for i in pending)
    _audit(db, actor, "DOCUMENTS_SHARED", r.resource_id, "COMPLETED", rid, worker_id=departing, corr=corr,
           summary=f"Shared {len(pending)} OneDrive document(s) ({names}) with {_name(db, successor)}; owner "
                   f"{_name(db, departing)} kept for retention (approval {approval}){_fault_note(mode)}",
           before=before, after=after, document_ids=pending, approval_ref=approval,
           **{"from": departing, "to": successor})
    raise_if_timeout_after_mutation(mode)
    return {"result_code": "COMPLETED", "shared_document_ids": pending, "resource": ser_resource(r),
            "request_id": rid}


# ---------------- delegation / forwarding cleanup ----------------

def remove_delegation(db: Session, resource_id: str, expected_worker_id: str | None, rid: str, *,
                      actor: str = "runtime", corr: dict | None = None) -> dict:
    r = get_resource(db, resource_id)
    check_expected_worker(r, expected_worker_id)
    if r.kind != "MAILBOX":
        raise SimError(400, "VALIDATION_ERROR", "Delegation cleanup applies to mailboxes only")
    mode = check_fault(db, "remove_delegation", resource_id)
    raise_for_http_fault(mode)
    attrs = dict(r.attributes or {})
    if not attrs.get("delegates") and not attrs.get("forwarding_address"):
        _audit(db, actor, "DELEGATION_REMOVED", resource_id, "ALREADY_IN_DESIRED_STATE", rid,
               worker_id=r.worker_id, corr=corr, summary=f"No change: {r.name} has no delegates or forwarding")
        return {"result_code": "ALREADY_IN_DESIRED_STATE", "resource": ser_resource(r), "request_id": rid}
    removed = {"delegates": attrs.get("delegates", []), "forwarding_address": attrs.get("forwarding_address")}
    before = {"delegates": list(removed["delegates"]), "forwarding_address": removed["forwarding_address"]}
    if mode != "SUCCESS_NO_MUTATION":
        attrs["delegates"], attrs["forwarding_address"] = [], None
        r.attributes = attrs
        flag_modified(r, "attributes")
        r.updated_at = now(db)
    cur = r.attributes or {}
    after = {"delegates": list(cur.get("delegates", [])), "forwarding_address": cur.get("forwarding_address")}
    parts = []
    if removed["delegates"]:
        n = len(removed["delegates"])
        parts.append(f"Removed {n} delegate{'s' if n != 1 else ''} (" + ", ".join(
            f"{_name(db, d.get('worker_id'))} {d.get('permission', '')}".strip() for d in removed["delegates"]) + ")")
    if removed["forwarding_address"]:
        parts.append(f"{'and' if parts else 'Removed'} external forwarding to {removed['forwarding_address']}")
    _audit(db, actor, "DELEGATION_REMOVED", resource_id, "COMPLETED", rid, worker_id=r.worker_id, corr=corr,
           summary=" ".join(parts) + f" on {r.name}{_fault_note(mode)}", before=before, after=after,
           removed=removed)
    raise_if_timeout_after_mutation(mode)
    return {"result_code": "COMPLETED", "removed": removed, "resource": ser_resource(r), "request_id": rid}


# ---------------- licences ----------------

def reclaim_license(db: Session, assignment_id: str, expected_worker_id: str | None, rid: str, *,
                    actor: str = "runtime", corr: dict | None = None) -> dict:
    advance_operations(db)
    lic = db.get(License, assignment_id)
    if not lic:
        raise SimError(404, "NOT_FOUND", f"Licence assignment {assignment_id} not found")
    if not expected_worker_id or lic.worker_id != expected_worker_id:
        raise SimError(409, "CONFLICT", "Licence does not belong to the expected worker",
                       {"reason": "IDENTITY_MISMATCH"})
    if lic.state == "REMOVED":
        _audit(db, actor, "LICENSE_RECLAIMED", assignment_id, "ALREADY_IN_DESIRED_STATE", rid,
               worker_id=lic.worker_id, corr=corr, summary=f"No change: {lic.sku} was already reclaimed")
        return {"result_code": "ALREADY_IN_DESIRED_STATE", "license": ser_license(lic), "request_id": rid}
    freshness = hold_status_mode(db, lic.worker_id)
    if freshness != "LIVE":
        detail = HOLD_STATUS_WAIT.format(f=freshness)
        _audit(db, actor, "LICENSE_RECLAIM_BLOCKED", assignment_id, "POLICY_BLOCKED", rid, worker_id=lic.worker_id,
               corr=corr, summary=f"Reclaim blocked: HOLD_STATUS_UNKNOWN (Purview freshness {freshness}); "
                                  f"{lic.sku} retained (state stays {lic.state})",
               before=lic.state, after=lic.state, reason="HOLD_STATUS_UNKNOWN", freshness=freshness)
        raise SimError(409, "POLICY_BLOCKED", detail, {"reason": "HOLD_STATUS_UNKNOWN", "freshness": freshness,
                                                       "reason_detail": detail})
    holds = db.query(Hold).filter(Hold.worker_id == lic.worker_id, Hold.active.is_(True)).all()
    if holds:
        ids = [h.hold_id for h in holds]
        _audit(db, actor, "LICENSE_RECLAIM_BLOCKED", assignment_id, "POLICY_BLOCKED", rid, worker_id=lic.worker_id,
               corr=corr, summary=f"Reclaim blocked: LEGAL_HOLD_ACTIVE ({', '.join(ids)}); {lic.sku} retained "
                                  f"(state stays {lic.state}). {LICENCE_HOLD_EXPLANATION}",
               before=lic.state, after=lic.state, hold_ids=ids, reason="LEGAL_HOLD_ACTIVE",
               reason_detail=LICENCE_HOLD_EXPLANATION)
        raise SimError(409, "POLICY_BLOCKED", f"Active legal hold: licence must be retained. {LICENCE_HOLD_EXPLANATION}",
                       {"reason": "LEGAL_HOLD_ACTIVE", "hold_ids": [h.hold_id for h in holds],
                        "reason_detail": LICENCE_HOLD_EXPLANATION})
    status = preservation_status(db, lic.worker_id)
    if not status["all_verified"]:
        pending = [i["resource_id"] for i in status["resources"] if i["preservation_state"] != "VERIFIED"]
        _audit(db, actor, "LICENSE_RECLAIM_BLOCKED", assignment_id, "POLICY_BLOCKED", rid, worker_id=lic.worker_id,
               corr=corr, summary=f"Reclaim blocked: PRESERVATION_NOT_VERIFIED ({', '.join(pending)}); "
                                  f"{lic.sku} retained", before=lic.state, after=lic.state,
               reason="PRESERVATION_NOT_VERIFIED")
        raise SimError(409, "POLICY_BLOCKED", "Preservation is not verified for all mailbox/OneDrive data",
                       {"reason": "PRESERVATION_NOT_VERIFIED"})
    mode = check_fault(db, "reclaim_license", assignment_id)
    raise_for_http_fault(mode)
    before = lic.state
    if mode != "SUCCESS_NO_MUTATION":
        lic.state, lic.updated_at = "REMOVED", now(db)
    _audit(db, actor, "LICENSE_RECLAIMED", assignment_id, "COMPLETED", rid, worker_id=lic.worker_id, corr=corr,
           summary=f"Licence {lic.sku} reclaimed: {before} -> {lic.state} (${lic.monthly_cost_usd}/month)"
                   f"{_fault_note(mode)}",
           before=before, after=lic.state)
    raise_if_timeout_after_mutation(mode)
    return {"result_code": "COMPLETED", "license": ser_license(lic), "request_id": rid}


# ---------------- calendar: cancel meetings the departing user organises ----------------

def ser_meeting(r: Resource) -> dict:
    a = r.attributes or {}
    return {"meeting_id": r.resource_id, "subject": a.get("subject", r.name), "organizer": a.get("organizer"),
            "mailbox_id": a.get("mailbox_id"), "recurrence": a.get("recurrence"),
            "series_start": a.get("series_start"), "attendees": list(a.get("attendees", [])),
            "state": a.get("state", "ACTIVE"), "attendees_notified": bool(a.get("attendees_notified")),
            "cancelled_at": a.get("cancelled_at")}


def organized_meetings(db: Session, worker_id: str) -> list[Resource]:
    rows = db.query(Resource).filter(Resource.kind == "CALENDAR_EVENT").order_by(Resource.resource_id).all()
    return [r for r in rows if (r.attributes or {}).get("organizer") == worker_id]


def meetings_view(db: Session, worker_id: str) -> dict:
    get_worker(db, worker_id)
    return {"worker_id": worker_id, "meetings": [ser_meeting(m) for m in organized_meetings(db, worker_id)],
            "limitation": ORGANIZER_LIMITATION, "observed_at": iso(now(db))}


def cancel_organized_meetings(db: Session, worker_id: str, body: dict, rid: str, *, actor: str = "runtime",
                              corr: dict | None = None) -> dict:
    """Model of Exchange Remove-CalendarEvents -CancelOrganizedMeetings (with -PreviewOnly). Cancels future
    meetings the user organises and notifies attendees. Not blocked by a hold: cancelled items are retained."""
    advance_operations(db)
    get_worker(db, worker_id)
    expected = body.get("expected_worker_id")
    if not expected:
        raise SimError(400, "VALIDATION_ERROR", "expected_worker_id is required for write operations")
    if expected != worker_id:
        raise SimError(409, "CONFLICT", "Target does not belong to the expected worker", {"reason": "IDENTITY_MISMATCH"})
    preview = bool(body.get("preview_only", False))
    meetings = organized_meetings(db, worker_id)
    active = [m for m in meetings if (m.attributes or {}).get("state") != "CANCELLED"]
    holds = [h.hold_id for h in active_holds_covering(db, worker_id, "MAILBOX")]
    base = {"worker_id": worker_id, "preview_only": preview, "limitation": ORGANIZER_LIMITATION,
            "hold_ids": holds, "hold_note": CALENDAR_HOLD_NOTE if holds else None}
    subjects = ", ".join((m.attributes or {}).get("subject", m.name) for m in active) or "none"
    if preview:
        _audit(db, actor, "CALENDAR_CANCEL_PREVIEWED", worker_id, "PREVIEW", rid, worker_id=worker_id, corr=corr,
               summary=f"Preview only: {len(active)} meeting(s) organised by {_name(db, worker_id)} would be "
                       f"cancelled ({subjects}); nothing changed")
        return {"result_code": "COMPLETED", **base, "would_cancel": [m.resource_id for m in active],
                "meetings": [ser_meeting(m) for m in meetings], "request_id": rid}
    mode = check_fault(db, "cancel_meetings", worker_id)
    raise_for_http_fault(mode)
    if not active:
        _audit(db, actor, "CALENDAR_MEETINGS_CANCELLED", worker_id, "ALREADY_IN_DESIRED_STATE", rid,
               worker_id=worker_id, corr=corr,
               summary=f"No change: no active meetings organised by {_name(db, worker_id)}")
        return {"result_code": "ALREADY_IN_DESIRED_STATE", **base, "cancelled": [],
                "meetings": [ser_meeting(m) for m in meetings], "request_id": rid}
    before = {m.resource_id: (m.attributes or {}).get("state") for m in active}
    if mode != "SUCCESS_NO_MUTATION":
        stamp = iso(now(db))
        for m in active:
            m.attributes = {**(m.attributes or {}), "state": "CANCELLED", "attendees_notified": True,
                            "cancelled_at": stamp}
            flag_modified(m, "attributes")
            m.updated_at = now(db)
    after = {m.resource_id: (m.attributes or {}).get("state") for m in active}
    _audit(db, actor, "CALENDAR_MEETINGS_CANCELLED", worker_id, "COMPLETED", rid, worker_id=worker_id, corr=corr,
           summary=f"Cancelled {len(active)} meeting(s) organised by {_name(db, worker_id)} ({subjects}); attendees "
                   f"notified. Organiser cannot be reassigned: successor creates a new series"
                   f"{'. Held content is retained' if holds else ''}{_fault_note(mode)}",
           before=before, after=after, meeting_ids=[m.resource_id for m in active], hold_ids=holds)
    raise_if_timeout_after_mutation(mode)
    return {"result_code": "COMPLETED", **base, "cancelled": [m.resource_id for m in active],
            "meetings": [ser_meeting(m) for m in meetings], "request_id": rid}


# ---------------- deletion guard (the prototype never deletes) ----------------

def delete_resource(db: Session, resource_id: str, expected_worker_id: str | None, rid: str, *,
                    actor: str = "runtime", corr: dict | None = None) -> None:
    r = get_resource(db, resource_id)
    check_expected_worker(r, expected_worker_id)
    freshness = hold_status_mode(db, r.worker_id)
    holds = [h.hold_id for h in active_holds_covering(db, r.worker_id, r.kind)]
    policies = [p.policy_id for p in policies_covering(db, r.kind)]
    if freshness != "LIVE":
        reason, detail = "HOLD_STATUS_UNKNOWN", HOLD_STATUS_WAIT.format(f=freshness)
    elif holds:
        reason = "LEGAL_HOLD_ACTIVE"
        detail = ("Deleting a held user's mailbox makes it an inactive mailbox: its content is preserved, not "
                  "purged." if r.kind == "MAILBOX" else
                  "A OneDrive or SharePoint site under a hold cannot be deleted." if r.kind in
                  ("ONEDRIVE", "SHAREPOINT_SITE") else "Content under a legal hold is preserved.")
    elif policies:
        reason = "RETENTION_POLICY"
        detail = ("A OneDrive or SharePoint site under a retention policy cannot be deleted."
                  if r.kind in ("ONEDRIVE", "SHAREPOINT_SITE") else
                  "Content covered by a retention policy is retained for the policy period.")
    else:
        reason, detail = "DELETION_NOT_AUTHORISED_IN_DEMO", "The prototype never deletes data (design: no deletion)."
    _audit(db, actor, "RESOURCE_DELETE_BLOCKED", resource_id, "POLICY_BLOCKED", rid, worker_id=r.worker_id,
           corr=corr, reason=reason, hold_ids=holds, policy_ids=policies, before="EXISTS", after="EXISTS",
           summary=f"Delete refused: {reason}"
                   f"{' (' + ', '.join(holds + policies) + ')' if reason in ('LEGAL_HOLD_ACTIVE', 'RETENTION_POLICY') else ''}"
                   f"; {r.name} kept. {detail}")
    raise SimError(409, "POLICY_BLOCKED", f"Deletion refused: {detail}",
                   {"reason": reason, "hold_ids": holds, "policy_ids": policies, "reason_detail": detail,
                    "deleted": False, "resource_id": resource_id})


# ---------------- purview ----------------

STALE_AGE = timedelta(hours=26)


def holds_for(db: Session, worker_id: str, data_scope: str | None = None) -> dict:
    get_worker(db, worker_id)
    scope = parse_data_scope(data_scope)
    mode = check_fault(db, "get_holds", worker_id)
    raise_for_http_fault(mode)
    freshness = hold_status_mode(db, worker_id)
    scope_echo = sorted(scope) if scope else "ALL"
    if freshness == "UNKNOWN":
        return {"worker_id": worker_id, "data_scope": scope_echo, "has_active_hold": None, "holds": [],
                "restrictions": [], "retention_policies": [], "freshness": "UNKNOWN", "observed_at": None,
                "checked_at": iso(now(db)), "status_detail": HOLD_STATUS_WAIT.format(f="UNKNOWN")}
    in_scope = (lambda kinds: True) if scope is None else (lambda kinds: bool(set(kinds or []) & scope))
    holds = [h for h in db.query(Hold).filter(Hold.worker_id == worker_id).all() if in_scope(h.scope)]
    active = [h for h in holds if h.active]
    resources = db.query(Resource).filter(Resource.worker_id == worker_id).order_by(Resource.resource_id).all()
    if scope is not None:
        resources = [r for r in resources if r.kind in scope]
    policies = [p for p in db.query(RetentionPolicy).order_by(RetentionPolicy.policy_id).all() if in_scope(p.scope)]
    observed = now(db) - STALE_AGE if freshness == "STALE" else now(db)
    out = {"worker_id": worker_id, "data_scope": scope_echo, "has_active_hold": bool(active),
           "holds": [ser_hold(h) for h in holds],
           "restrictions": sorted({f"NO_DELETE_{k}" for h in active for k in h.scope if scope is None or k in scope}
                                  | ({"RETAIN_LICENSE"} if active else set())),
           "retention_policies": [ser_policy(p, resources) for p in policies],
           "freshness": freshness, "observed_at": iso(observed)}
    if freshness == "STALE":
        out["status_detail"] = HOLD_STATUS_WAIT.format(f="STALE")
    return out


# ---------------- portal views (UI only; the runtime contract is unchanged) ----------------

RECLAIM_ACTIONS = ("LICENSE_RECLAIM_BLOCKED", "LICENSE_RECLAIMED")


def license_effective(db: Session, lic: License) -> dict:
    """Licence row for the portal: effective status (RECLAIMED / RETAINED under hold / ASSIGNED) and the
    last reclaim attempt from the audit trail."""
    holds = [h.hold_id for h in db.query(Hold).filter(Hold.worker_id == lic.worker_id, Hold.active.is_(True)).all()]
    if lic.state == "REMOVED":
        status, label = "RECLAIMED", "RECLAIMED"
    elif holds:
        status, label = "RETAINED_LEGAL_HOLD", "RETAINED — legal hold"
    else:
        status, label = lic.state, lic.state
    last = (db.query(AuditEvent).filter(AuditEvent.target_id == lic.assignment_id,
                                        AuditEvent.action.in_(RECLAIM_ACTIONS))
            .order_by(AuditEvent.event_id.desc()).first())
    attempt = None
    if last:
        d = last.detail or {}
        attempt = {"at": iso(last.at), "actor": last.actor, "outcome": last.outcome,
                   "reason": d.get("reason") or ("LEGAL_HOLD_ACTIVE" if d.get("hold_ids") else None),
                   "hold_ids": d.get("hold_ids", []), "summary": d.get("summary"),
                   "case_id": (d.get("correlation") or {}).get("case_id")}
    return {**ser_license(lic), "effective_status": status, "effective_label": label, "active_hold_ids": holds,
            "last_reclaim_attempt": attempt}


def _fallback_summary(e: AuditEvent, names: dict | None = None) -> str:
    """Summary for audit rows written before summaries were recorded (older databases)."""
    d = e.detail or {}
    names = names or {}
    if e.action == "OWNERSHIP_TRANSFERRED":
        return (f"Owner {names.get(d.get('from'), d.get('from'))} -> {names.get(d.get('to'), d.get('to'))} "
                f"(approval {d.get('approval_ref')})")
    if e.action == "DELEGATION_REMOVED":
        rm = d.get("removed") or {}
        return (f"Removed {len(rm.get('delegates') or [])} delegate(s)"
                + (f" and forwarding to {rm['forwarding_address']}" if rm.get("forwarding_address") else ""))
    if e.action == "LICENSE_RECLAIM_BLOCKED":
        return f"Reclaim blocked: LEGAL_HOLD_ACTIVE ({', '.join(d.get('hold_ids') or [])})"
    if e.action == "LICENSE_RECLAIMED":
        return "Licence reclaimed: ASSIGNED -> REMOVED"
    if e.action == "PRESERVE_REQUESTED":
        return f"Preservation requested ({d.get('operation_id', '')})"
    if e.action.startswith("OPERATION_"):
        return f"Operation {d.get('operation_id', '')} {e.outcome}"
    if e.action == "SCENARIO_RESET":
        return f"Scenario re-seeded ({d.get('seed_version', '')})"
    if e.action == "FAULT_CONFIGURED":
        return f"Fault {d.get('mode')} on {d.get('operation')} (occurrence {d.get('occurrence', 1)})"
    if e.action == "CLOCK_ADVANCED":
        return f"Scenario clock +{d.get('seconds')} s"
    if e.action == "HOLD_SET":
        return f"Hold {'activated' if d.get('active') else 'released'}"
    return ""


def ser_audit(e: AuditEvent, names: dict | None = None, keys_by_request: dict | None = None) -> dict:
    """names: worker_id -> display name; keys_by_request: request_id -> Idempotency-Key, used to recover the
    correlation of rows written before it was recorded at write time."""
    d = e.detail or {}
    corr = d.get("correlation") or {}
    if not corr and keys_by_request and e.request_id in keys_by_request:
        corr = correlation(keys_by_request[e.request_id])
    return {"event_id": e.event_id, "at": iso(e.at), "actor": e.actor, "action": e.action,
            "target_id": e.target_id, "outcome": e.outcome, "request_id": e.request_id, "detail": d,
            "summary": d.get("summary") or _fallback_summary(e, names), "worker_id": d.get("worker_id"),
            "idempotency_key": corr.get("idempotency_key"), "execution_id": corr.get("execution_id"),
            "case_id": corr.get("case_id")}


def worker_target_ids(db: Session, worker_id: str) -> set[str]:
    ids = {r.resource_id for r in db.query(Resource).filter(Resource.worker_id == worker_id).all()}
    ids |= {x.assignment_id for x in db.query(License).filter(License.worker_id == worker_id).all()}
    ids |= {h.hold_id for h in db.query(Hold).filter(Hold.worker_id == worker_id).all()}
    return ids
