"""Scenario seed / reset (SupportFlo design section 14.6). Resets only this simulator's own tenant data.

Reset keeps: the tenant row, audit history, clock change history, ended scenario runs, ISUs, OAuth clients (credentials),
webhook subscriptions and console users. Security groups and permissions are re-applied from the fixture on every seed.
"""
import hashlib
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import delete, select, text, update

from app.core.config import BACKEND_DIR, REPO_DIR, get_settings
from app.core.errors import DomainError, not_found, validation
from app.core.ids import det_wid
from app.models import (BpDefinition, BpDefinitionStep, BpPolicyPermission, ConsoleUser, DomainPermission, FaultRule,
                        IntegrationSystemUser, IsuSecurityGroup, Location, OAuthClient, Position, ScenarioRun, SecurityGroup,
                        SupervisoryOrganization, Tenant, TerminationReason, WebhookDelivery, WorkdayAccount, Worker, WorkerIdentifier,
                        WorkerJob, WorkerRole)
from app.security.hashing import hash_secret, random_secret
from app.services import audit, bp_engine, clock, counters, profile as profile_svc, terminations as term_svc, workers as wsvc

FIXTURE_DIR = BACKEND_DIR / "app" / "fixtures"

# tenant-scoped scenario tables, deleted child-first on reset (audit_events / clock_changes / scenario_runs are kept)
RESET_TABLES = ["idempotency_records", "fault_injection_log", "fault_rules", "reconciliation_findings", "reconciliation_runs",
                "webhook_deliveries", "outbox_events", "import_messages", "bp_event_history", "bp_step_assignees", "bp_event_steps",
                "termination_versions", "terminations", "import_items", "import_processes", "workday_accounts", "bp_events",
                "worker_roles", "worker_identifiers", "worker_jobs", "positions", "workers", "supervisory_organizations", "locations",
                "termination_reasons", "tenant_profiles", "jobs", "supportflo_offboarding_status"]


def list_fixtures() -> list[dict]:
    out = []
    for p in sorted(FIXTURE_DIR.glob("*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        full = load_fixture(data["fixture_id"])
        out.append({"fixture_id": data["fixture_id"], "version": data["version"], "sha256": fixture_sha(data["fixture_id"]),
                    "description": data.get("description", ""),
                    "workers": len(full["workers"]) + int(full.get("generated_workers", {}).get("count", 0))})
    return out


def fixture_sha(fixture_id: str) -> str:
    h = hashlib.sha256()
    data = json.loads((FIXTURE_DIR / f"{fixture_id}.json").read_text(encoding="utf-8"))
    if data.get("extends"):
        h.update(fixture_sha(data["extends"]).encode())
    h.update((FIXTURE_DIR / f"{fixture_id}.json").read_bytes())
    return h.hexdigest()


def load_fixture(fixture_id: str) -> dict:
    p = FIXTURE_DIR / f"{fixture_id}.json"
    if not p.exists() or not fixture_id.replace("-", "").isalnum():
        raise not_found("Fixture", "fixture_id")
    data = json.loads(p.read_text(encoding="utf-8"))
    if data.get("extends"):
        base = load_fixture(data["extends"])
        base.update({k: v for k, v in data.items() if k != "extends"})
        return base
    return data


def ensure_tenant(db, alias: str, display: str) -> Tenant:
    t = db.execute(select(Tenant).where(Tenant.tenant_alias == alias)).scalar_one_or_none()
    if t is None:
        t = Tenant(tenant_alias=alias, display_name=display)
        db.add(t)
        db.flush()
    return t


def reset_tenant_data(db, tenant_id: int) -> None:
    db.execute(update(SupervisoryOrganization).where(SupervisoryOrganization.tenant_id == tenant_id).values(manager_worker_id=None, parent_id=None))
    db.execute(text("UPDATE worker_jobs SET ended_by_termination_id = NULL WHERE tenant_id = :t"), {"t": tenant_id})
    db.execute(text("UPDATE workday_accounts SET last_changed_by_event_id = NULL WHERE tenant_id = :t"), {"t": tenant_id})
    db.execute(text("UPDATE bp_events SET import_item_id = NULL WHERE tenant_id = :t"), {"t": tenant_id})
    for tbl in RESET_TABLES:
        if tbl == "workday_accounts":
            db.execute(text("DELETE FROM terminations WHERE tenant_id = :t"), {"t": tenant_id})
        db.execute(text(f"DELETE FROM {tbl} WHERE tenant_id = :t"), {"t": tenant_id})  # noqa: S608 - fixed table names
        if tbl == "bp_events":
            db.execute(text("DELETE FROM bp_definition_steps WHERE definition_id IN (SELECT id FROM bp_definitions WHERE tenant_id = :t)"),
                       {"t": tenant_id})
            db.execute(text("DELETE FROM bp_definitions WHERE tenant_id = :t"), {"t": tenant_id})
    db.execute(text("DELETE FROM tenant_counters WHERE tenant_id = :t AND name <> 'audit_head'"), {"t": tenant_id})
    db.execute(text("UPDATE scenario_runs SET status = 'ENDED', ended_at = now() WHERE tenant_id = :t AND status = 'ACTIVE'"), {"t": tenant_id})
    db.flush()


def _ctx(db, tenant, actor):
    from app.core.ids import new_request_id
    from app.services.context import Ctx
    return Ctx(db=db, tenant=tenant, actor_type="SYSTEM", actor_ref=actor, surface="SYSTEM", request_id=new_request_id())


def seed(db, fixture_id: str, run_key: str, actor: str = "system", tenant_alias: str | None = None,
         clock_start: datetime | None = None) -> dict:
    fx = load_fixture(fixture_id)
    alias = tenant_alias or fx["tenant"]["tenant_alias"]
    tenant = ensure_tenant(db, alias, fx["tenant"]["display_name"])
    t = tenant.id
    if db.execute(select(ScenarioRun).where(ScenarioRun.tenant_id == t, ScenarioRun.run_key == run_key)).first():
        raise DomainError("SIM-RUN-KEY-EXISTS", f"run_key {run_key} was already used for this tenant.", 409, kind="conflict", field="run_key")
    reset_tenant_data(db, t)
    profile_svc.create_version(db, t, fx.get("profile", {}), created_by=actor)
    start = clock_start or datetime.fromisoformat(fx["clock_start"].replace("Z", "+00:00"))
    c = clock._row(db, t, lock=True)
    c.mode, c.frozen_at, c.offset_ms = "FROZEN", start, 0
    db.flush()
    for name, value in fx.get("counters", {}).items():
        counters.set_value(db, t, name, value)
    ctx = _ctx(db, tenant, actor)
    created: dict[str, int] = {}

    def wid(kind, ref):
        return det_wid(alias, kind, ref)

    locs = {}
    for l in fx["locations"]:
        locs[l["location_id"]] = Location(tenant_id=t, wid=wid("loc", l["location_id"]), location_id=l["location_id"], name=l["name"],
                                          country_code=l["country_code"], country_name=l["country_name"], timezone=l["timezone"])
        db.add(locs[l["location_id"]])
    orgs = {}
    for o in fx["organizations"]:
        orgs[o["org_ref_id"]] = SupervisoryOrganization(tenant_id=t, wid=wid("org", o["org_ref_id"]), org_ref_id=o["org_ref_id"],
                                                        name=o["name"], code=o["code"])
        db.add(orgs[o["org_ref_id"]])
    db.flush()
    for o in fx["organizations"]:
        if o.get("parent"):
            orgs[o["org_ref_id"]].parent_id = orgs[o["parent"]].id
    positions = {}
    for p in fx["positions"]:
        positions[p["position_id"]] = Position(tenant_id=t, wid=wid("pos", p["position_id"]), position_id=p["position_id"],
                                               job_profile_id=p["profile_id"], job_profile_name=p["profile"], business_title=p["title"],
                                               job_type=p.get("job_type", "Regular"), cost_center=p.get("cost_center", "CC-0000"),
                                               location_id=locs[p["location"]].id, sup_org_id=orgs[p["org"]].id, status="VACANT")
        db.add(positions[p["position_id"]])
    for r in fx["termination_reasons"]:
        db.add(TerminationReason(tenant_id=t, wid=wid("reason", r["reason_ref_id"]), reason_ref_id=r["reason_ref_id"], name=r["name"],
                                 category=r["category"], exit_type=r["exit_type"], applies_to=r["applies_to"], active=r.get("active", True)))
    for d in fx["bp_definitions"]:
        bd = BpDefinition(tenant_id=t, wid=wid("bpdef", d["bp_type"]), bp_type=d["bp_type"], name=d["name"], version=1, is_active=True)
        for s in d["steps"]:
            bd.steps.append(BpDefinitionStep(wid=wid("bpstep", d["bp_type"] + s["order"]), step_order=s["order"], step_type=s["type"],
                                             name=s["name"], assignee_rule=s.get("rule"), service_action=s.get("service"),
                                             due_days=s.get("due_days", 2), is_participation=s.get("participation", False)))
        db.add(bd)
    db.flush()
    workers_fx = list(fx["workers"])
    gen = fx.get("generated_workers")
    if gen:
        pos_fx = []
        for i in range(gen["count"]):
            n = gen["start"] + i
            num = f"{gen['number_prefix']}{n}"
            pid = f"P-BULK-{n}"
            positions[pid] = Position(tenant_id=t, wid=wid("pos", pid), position_id=pid, job_profile_id="JP-OPS", job_profile_name="Operations Associate",
                                      business_title="Operations Associate", location_id=locs[gen["location"]].id,
                                      sup_org_id=orgs[gen["org"]].id, status="VACANT", cost_center="CC-2100")
            pos_fx.append(positions[pid])
            workers_fx.append({"number": num, "first": "Bulk", "last": f"Worker {n}", "email": f"bulk.{n}@demo-enterprise.example",
                               "hire": gen["hire"], "jobs": [{"position": pid, "employment_id": f"EMPLOYMENT-{num.split('-', 1)[1]}-IN", "start": gen["hire"]}],
                               "account": f"bulk.{n}"})
        db.add_all(pos_fx)
        db.flush()
    wmap = {}
    for w in workers_fx:
        wt = w.get("type", "EMPLOYEE")
        hire = date.fromisoformat(w["hire"])
        wk = Worker(tenant_id=t, wid=wid("worker", w["number"]), person_wid=wid("person", w["number"]), worker_number=w["number"], worker_type=wt,
                    legal_first_name=w["first"], legal_last_name=w["last"], work_email=w.get("email"), work_phone=w.get("phone"),
                    original_hire_date=hire, hire_date=hire, active=True)
        db.add(wk)
        wmap[w["number"]] = wk
    db.flush()
    for w in workers_fx:
        wk = wmap[w["number"]]
        db.add(WorkerIdentifier(tenant_id=t, worker_id=wk.id, id_type="EMPLOYEE_ID" if wk.worker_type == "EMPLOYEE" else "CONTINGENT_WORKER_ID",
                                value=wk.worker_number))
        for j in w["jobs"]:
            pos = positions[j["position"]]
            pos.status = "FILLED"
            db.add(WorkerJob(tenant_id=t, wid=wid("job", j["employment_id"]), worker_id=wk.id, position_id=pos.id,
                             is_primary=not j.get("additional", False), start_date=date.fromisoformat(j["start"]),
                             employment_id=j["employment_id"], status="ACTIVE"))
        if w.get("account"):
            db.add(WorkdayAccount(tenant_id=t, wid=wid("account", w["account"]), worker_id=wk.id, user_name=w["account"],
                                  account_disabled=bool(w.get("account_disabled", False))))
            db.add(WorkerIdentifier(tenant_id=t, worker_id=wk.id, id_type="USER_ID", value=w["account"]))
        for role in w.get("roles", []):
            db.add(WorkerRole(tenant_id=t, worker_id=wk.id, role_name=role))
    db.flush()
    for o in fx["organizations"]:
        if o.get("manager"):
            orgs[o["org_ref_id"]].manager_worker_id = wmap[o["manager"]].id
    db.flush()
    created.update(locations=len(locs), organizations=len(orgs), positions=len(positions), workers=len(wmap))
    _apply_security(db, tenant, fx, orgs)
    for fr in fx.get("fault_rules", []):
        db.add(FaultRule(tenant_id=t, scenario_key=fr.get("scenario_key"), surface=fr["surface"], operation=fr["operation"],
                         target_match=fr.get("target_match", {}), occurrence=fr.get("occurrence"), every=fr.get("every", False),
                         mode=fr["mode"], params=fr.get("params", {}), enabled=fr.get("enabled", True)))
    db.flush()
    # replay fixture history through the real services at historical logical times
    for h in fx.get("history", []):
        at = datetime.fromisoformat(h["at"].replace("Z", "+00:00"))
        clock.set_to(db, t, at, actor, f"fixture history: {h['action']} {h['worker']}", allow_backwards=True)
        hctx = _ctx(db, tenant, "fixture-history")
        worker = wsvc.get_worker_by_number(hctx, h["worker"])
        if h["action"] == "terminate":
            if h.get("seq"):
                counters.set_value(db, t, "exit_seq", h["seq"] - 1)
                counters.set_value(db, t, "event_seq", h["seq"] - 1)
            term = term_svc.initiate(hctx, worker, term_svc.TerminationInput(
                kind="TERMINATION" if worker.worker_type == "EMPLOYEE" else "CONTRACT_END",
                termination_date=date.fromisoformat(h["termination_date"]), primary_reason_ref=h["reason"],
                auto_complete=h.get("auto_complete", False), exit_id=h.get("exit_id"), approval_ref=h.get("approval_ref")),
                initiator_type="CONSOLE_USER")
            for _ in range(h.get("approve_steps", 0)):
                ev = bp_engine.get_event(hctx, pk=term.bp_event_id)
                step = bp_engine.current_step(ev)
                bp_engine.approve(hctx, step.wid, "fixture history approval")
        elif h["action"] == "rehire":
            term_svc.rehire(hctx, worker, date.fromisoformat(h["hire_date"]), h["position"], h.get("employment_id"),
                            h.get("reactivate_account", False), "fixture history")
        db.flush()
    clock.set_to(db, t, start, actor, "fixture clock_start", allow_backwards=True)
    for name, value in fx.get("counters", {}).items():
        counters.set_value(db, t, name, value)
    # fixture history events stay in the poll feed but are not pushed to webhook subscribers
    db.execute(delete(WebhookDelivery).where(WebhookDelivery.tenant_id == t))
    ctx = _ctx(db, tenant, actor)
    for w in wsvc.list_workers(ctx, include_terminated=True):
        wsvc.sync_worker(ctx, w)
    run = ScenarioRun(tenant_id=t, run_key=run_key, fixture_id=fx["fixture_id"], fixture_version=fx["version"],
                      fixture_sha256=fixture_sha(fixture_id), status="ACTIVE")
    db.add(run)
    db.flush()
    credentials = _ensure_principals(db, tenant, fx)
    users = _ensure_demo_users(db, tenant, fx)
    audit.record(ctx, "SCENARIO_SEEDED", "SCENARIO_RUN", run_key, after={"fixture_id": fx["fixture_id"], "fixture_sha256": run.fixture_sha256,
                                                                         "created": created})
    result = {"run_key": run_key, "fixture_id": fx["fixture_id"], "fixture_sha256": run.fixture_sha256, "tenant_alias": alias,
              "created": created, "new_credentials": credentials, "new_console_users": users}
    return result


def _apply_security(db, tenant: Tenant, fx: dict, orgs: dict) -> None:
    t = tenant.id
    groups = {}
    for g in fx.get("security_groups", []):
        sg = db.execute(select(SecurityGroup).where(SecurityGroup.tenant_id == t, SecurityGroup.name == g["name"])).scalar_one_or_none()
        if sg is None:
            sg = SecurityGroup(tenant_id=t, name=g["name"], group_type=g["type"])
            db.add(sg)
        sg.group_type = g["type"]
        sg.constrained_org_ids = [orgs[o].id for o in g.get("constrained_orgs", [])]
        db.flush()
        db.execute(delete(DomainPermission).where(DomainPermission.group_id == sg.id))
        db.execute(delete(BpPolicyPermission).where(BpPolicyPermission.group_id == sg.id))
        for dom, flags in g.get("domains", {}).items():
            db.add(DomainPermission(group_id=sg.id, domain_name=dom, rest_view="V" in flags, rest_modify="M" in flags,
                                    soap_get="G" in flags, soap_put="P" in flags))
        for bpt, actions in g.get("bp", {}).items():
            for a in actions:
                db.add(BpPolicyPermission(group_id=sg.id, bp_type=bpt, action=a))
        groups[g["name"]] = sg
    db.flush()
    db.expire_all()


def _ensure_principals(db, tenant: Tenant, fx: dict) -> list[dict]:
    """Create ISUs / OAuth clients that do not exist yet. Secrets are generated and returned ONCE (never stored in clear)."""
    t = tenant.id
    out = []
    groups = {g.name: g for g in db.execute(select(SecurityGroup).where(SecurityGroup.tenant_id == t)).scalars()}
    isus = {}
    for i in fx.get("isus", []):
        isu = db.execute(select(IntegrationSystemUser).where(IntegrationSystemUser.tenant_id == t, IntegrationSystemUser.user_name == i["user_name"])).scalar_one_or_none()
        if isu is None:
            pw = random_secret(18)
            isu = IntegrationSystemUser(tenant_id=t, user_name=i["user_name"], password_hash=hash_secret(pw), password_changed_at=datetime.now(timezone.utc))
            db.add(isu)
            db.flush()
            out.append({"type": "ISU", "soap_username": f"{i['user_name']}@{tenant.tenant_alias}", "password": pw})
        db.execute(delete(IsuSecurityGroup).where(IsuSecurityGroup.isu_id == isu.id))
        for gname in i["groups"]:
            db.add(IsuSecurityGroup(isu_id=isu.id, group_id=groups[gname].id))
        isus[i["user_name"]] = isu
    db.flush()
    for c in fx.get("oauth_clients", []):
        cl = db.execute(select(OAuthClient).where(OAuthClient.client_id == c["client_id"])).scalar_one_or_none()
        if cl is None:
            secret = random_secret(32)
            cl = OAuthClient(tenant_id=t, client_id=c["client_id"], secret_hash=hash_secret(secret), isu_id=isus[c["isu"]].id, scopes=c["scopes"])
            db.add(cl)
            out.append({"type": "OAUTH_CLIENT", "client_id": c["client_id"], "client_secret": secret})
        elif cl.tenant_id != t:
            raise validation("SIM-CLIENT-ID-TAKEN", f"client_id {c['client_id']} belongs to another tenant.", "client_id")
        else:
            cl.isu_id, cl.scopes = isus[c["isu"]].id, c["scopes"]
    db.flush()
    db.expire_all()
    return out


def _ensure_demo_users(db, tenant: Tenant, fx: dict) -> list[dict]:
    if get_settings().production_like:
        return []
    out = []
    for u in fx.get("console_demo_users", []):
        cu = db.execute(select(ConsoleUser).where(ConsoleUser.username == u["username"])).scalar_one_or_none()
        if cu is None:
            pw = random_secret(12)
            cu = ConsoleUser(username=u["username"], display_name=u["display_name"], password_hash=hash_secret(pw), roles=u["roles"],
                             tenant_ids=[tenant.id], worker_number=u.get("worker"))
            db.add(cu)
            out.append({"username": u["username"], "password": pw, "roles": u["roles"]})
        elif tenant.id not in (cu.tenant_ids or []):
            cu.tenant_ids = list(cu.tenant_ids or []) + [tenant.id]
    db.flush()
    return out


def save_local_credentials(result: dict) -> Path | None:
    """Development convenience: write newly generated credentials to ./.local/seed-credentials.json (git-ignored)."""
    if get_settings().production_like or not (result.get("new_credentials") or result.get("new_console_users")):
        return None
    d = Path(get_settings().local_secrets_dir)
    d.mkdir(parents=True, exist_ok=True)
    p = d / "seed-credentials.json"
    existing = json.loads(p.read_text()) if p.exists() else {}
    existing.setdefault(result["tenant_alias"], {"credentials": [], "console_users": []})
    existing[result["tenant_alias"]]["credentials"] += result.get("new_credentials", [])
    existing[result["tenant_alias"]]["console_users"] += result.get("new_console_users", [])
    p.write_text(json.dumps(existing, indent=2))
    try:
        os.chmod(p, 0o600)
    except OSError:  # Windows: ACLs apply instead
        pass
    return p
