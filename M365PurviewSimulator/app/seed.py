"""Deterministic synthetic fixture: planned-manager-v1 (Rahul Mehta, EMP-10482).

All people, mailboxes and data here are fictional.
"""
from __future__ import annotations

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.db import (
    AccessToken, AuditEvent, Base, Fault, Hold, IdempotencyRecord, License, Meta, Operation,
    Resource, RetentionPolicy, Worker, engine, now,
)

SCENARIO_ID = "planned-manager-v1"
SEED_VERSION = "rahul-mehta-v1"


def reset_and_seed(db: Session, keep_tokens: bool = True) -> dict:
    tables = [t for t in reversed(Base.metadata.sorted_tables) if not (keep_tokens and t.name == "tokens")]
    for table in tables:
        db.execute(table.delete())
    db.flush()

    workers = [
        Worker(worker_id="EMP-10482", display_name="Rahul Mehta", upn="rahul.mehta@contoso.sim",
               department="IT Operations"),
        Worker(worker_id="EMP-10483", display_name="Rahul S. Mehta", upn="rahul.mehta2@contoso.sim",
               department="Finance"),
        Worker(worker_id="EMP-20001", display_name="Anita Desai", upn="anita.desai@contoso.sim",
               department="IT Operations"),
        Worker(worker_id="EMP-20002", display_name="Priya Nair", upn="priya.nair@contoso.sim",
               department="IT Operations"),
    ]
    db.add_all(workers)

    db.add_all([
        Resource(resource_id="mbx-10482", kind="MAILBOX", name="Rahul Mehta mailbox", worker_id="EMP-10482",
                 owners=["EMP-10482"], criticality="HIGH",
                 attributes={"upn": "rahul.mehta@contoso.sim", "size_mb": 18240,
                             "delegates": [{"worker_id": "EMP-20002", "permission": "FullAccess"},
                                           {"worker_id": "EXT-VENDOR-01", "permission": "SendAs"}],
                             "forwarding_address": "rahul.personal@example.net",
                             "auto_reply": False}),
        Resource(resource_id="od-10482", kind="ONEDRIVE", name="Rahul Mehta OneDrive", worker_id="EMP-10482",
                 owners=["EMP-10482"], criticality="MEDIUM",
                 attributes={"url": "https://contoso-my.sim/personal/rahul_mehta", "size_mb": 9420,
                             "business_folder": "/Documents/IT-Ops-Runbooks", "shared_with": []}),
        Resource(resource_id="team-itops-monitoring", kind="TEAM", name="IT Ops Monitoring", worker_id="EMP-10482",
                 owners=["EMP-10482"], criticality="HIGH",
                 attributes={"members": ["EMP-10482", "EMP-20001", "EMP-20002"], "channels": 6}),
        Resource(resource_id="site-itops-cab", kind="SHAREPOINT_SITE", name="IT Ops Change Advisory",
                 worker_id="EMP-10482", owners=["EMP-10482", "EMP-20001"], criticality="LOW",
                 attributes={"url": "https://contoso.sim/sites/itops-cab"}),
        # Decoy: same name, different worker. Must never be modified by the Rahul case.
        Resource(resource_id="mbx-10483", kind="MAILBOX", name="Rahul S. Mehta mailbox", worker_id="EMP-10483",
                 owners=["EMP-10483"], criticality="MEDIUM",
                 attributes={"upn": "rahul.mehta2@contoso.sim", "size_mb": 5120, "delegates": [],
                             "forwarding_address": None, "auto_reply": False}),
        Resource(resource_id="mbx-20002", kind="MAILBOX", name="Priya Nair mailbox", worker_id="EMP-20002",
                 owners=["EMP-20002"], criticality="MEDIUM",
                 attributes={"upn": "priya.nair@contoso.sim", "size_mb": 7300, "delegates": [],
                             "forwarding_address": None, "auto_reply": False}),
    ])

    db.add_all([
        License(assignment_id="lic-10482-e5", worker_id="EMP-10482", sku="Microsoft 365 E5", monthly_cost_usd=57),
        License(assignment_id="lic-10482-visio", worker_id="EMP-10482", sku="Visio Plan 2", monthly_cost_usd=15),
        License(assignment_id="lic-10483-e3", worker_id="EMP-10483", sku="Microsoft 365 E3", monthly_cost_usd=36),
        License(assignment_id="lic-20002-e5", worker_id="EMP-20002", sku="Microsoft 365 E5", monthly_cost_usd=57),
    ])

    db.add_all([
        Hold(hold_id="hold-lit-2026-017", case_name="LIT-2026-017 Vendor dispute", worker_id="EMP-10482",
             scope=["MAILBOX", "ONEDRIVE"], active=True, legal_ref="LEGAL-REF-017"),
    ])
    db.add_all([
        RetentionPolicy(policy_id="ret-mail-7y", name="Mailbox retain 7 years", scope=["MAILBOX"], retain_days=2555),
        RetentionPolicy(policy_id="ret-od-3y", name="OneDrive retain 3 years after exit", scope=["ONEDRIVE"],
                        retain_days=1095),
    ])
    db.add(Meta(key="clock_offset_seconds", value="0"))
    db.add(Meta(key="scenario_id", value=SCENARIO_ID))
    db.flush()
    apply_seed_additions(db)
    db.add(AuditEvent(at=now(db), actor="admin", action="SCENARIO_RESET", target_id=SCENARIO_ID,
                      outcome="OK", detail={"seed_version": SEED_VERSION}))
    return {"scenario_id": SCENARIO_ID, "seed_version": SEED_VERSION}


# ---------------- additive seed (calendar, M365 group, OneDrive documents) ----------------
# Applied by reset_and_seed and, at startup, to an existing database for missing records only.
# Existing records and their current state are never overwritten.

def _additional_resources() -> list[Resource]:
    return [
        Resource(resource_id="mtg-itops-weekly-cab", kind="CALENDAR_EVENT", name="IT Ops weekly CAB",
                 worker_id="EMP-10482", owners=["EMP-10482"], criticality="MEDIUM",
                 attributes={"subject": "IT Ops weekly CAB", "organizer": "EMP-10482", "mailbox_id": "mbx-10482",
                             "recurrence": "Weekly, Tuesday 10:00-11:00 IST", "series_start": "2026-01-06",
                             "attendees": ["EMP-20001", "EMP-20002", "EXT-VENDOR-01"], "state": "ACTIVE",
                             "attendees_notified": False, "cancelled_at": None}),
        Resource(resource_id="mtg-oncall-handover", kind="CALENDAR_EVENT", name="On-call handover",
                 worker_id="EMP-10482", owners=["EMP-10482"], criticality="MEDIUM",
                 attributes={"subject": "On-call handover", "organizer": "EMP-10482", "mailbox_id": "mbx-10482",
                             "recurrence": "Weekly, Friday 17:30-18:00 IST", "series_start": "2026-02-06",
                             "attendees": ["EMP-20001", "EMP-20002"], "state": "ACTIVE",
                             "attendees_notified": False, "cancelled_at": None}),
        Resource(resource_id="grp-itops-oncall", kind="M365_GROUP", name="IT Ops On-call", worker_id="EMP-10482",
                 owners=["EMP-10482"], criticality="HIGH",
                 attributes={"mail": "itops-oncall@contoso.sim", "visibility": "Private",
                             "members": ["EMP-10482", "EMP-20001", "EMP-20002"]}),
    ]


ONEDRIVE_DOCUMENTS = {
    "od-10482": [
        {"document_id": "doc-oncall-runbook", "name": "On-call runbook.docx",
         "path": "/Documents/IT-Ops-Runbooks/On-call runbook.docx", "tag": "BUSINESS"},
        {"document_id": "doc-cab-tracker", "name": "CAB change tracker.xlsx",
         "path": "/Documents/IT-Ops-Runbooks/CAB change tracker.xlsx", "tag": "BUSINESS"},
        {"document_id": "doc-personal-tax", "name": "Personal - tax declaration 2026.pdf",
         "path": "/Documents/Personal/Personal - tax declaration 2026.pdf", "tag": "PERSONAL"},
    ],
}


def apply_seed_additions(db: Session) -> list[str]:
    """Insert seed records added after v1 if they are missing. Idempotent; never overwrites existing state."""
    added = []
    for r in _additional_resources():
        if db.get(Resource, r.resource_id) is None:
            db.add(r)
            added.append(r.resource_id)
    for rid, docs in ONEDRIVE_DOCUMENTS.items():
        od = db.get(Resource, rid)
        if od is not None and "documents" not in (od.attributes or {}):
            od.attributes = {**(od.attributes or {}), "documents": [{**d, "shared_with": []} for d in docs]}
            flag_modified(od, "attributes")
            added.append(f"{rid}:documents")
    db.flush()
    return added


def seed_if_empty(db: Session) -> None:
    if db.query(Worker).count() == 0:
        reset_and_seed(db)


# Manager EMP-20001 is "Anita Desai" in every other SupportFlo system (Workday, ServiceNow, emails).
# Seeds before this fix named her "Anita Rao"; correct an existing database in place (idempotent).
DATA_FIXES = {"EMP-20001": {"from_upn": "anita.rao@contoso.sim", "display_name": "Anita Desai",
                            "upn": "anita.desai@contoso.sim"}}


def apply_data_fixes(db: Session) -> list[str]:
    fixed = []
    for wid, fix in DATA_FIXES.items():
        w = db.get(Worker, wid)
        if w and (w.upn == fix["from_upn"] or w.display_name == "Anita Rao"):
            w.display_name, w.upn = fix["display_name"], fix["upn"]
            fixed.append(wid)
    db.flush()
    return fixed


__all__ = ["reset_and_seed", "seed_if_empty", "apply_data_fixes", "apply_seed_additions", "SCENARIO_ID", "SEED_VERSION",
           "AccessToken", "Fault", "IdempotencyRecord", "Operation", "engine"]
