"""Console admin plane /console/v1/admin (SCENARIO_ADMIN / SECURITY_ADMIN). Secrets are returned once and never stored in clear."""
import hashlib
import hmac
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, func, select, text

from app.api.common import direct, console_ctx, iso, mutate, require_roles
from app.api.native import _json
from app.core.config import get_settings
from app.core.errors import DomainError, conflict, not_found, validation
from app.models import (BpDefinition, BpDefinitionStep, BpPolicyPermission, ConsoleUser, DomainPermission, FaultInjectionLog, FaultRule,
                        IntegrationSystemUser, IsuSecurityGroup, Job, OAuthClient, OAuthToken, ScenarioRun, SecurityGroup, TenantProfile)
from app.security import console_auth
from app.security.hashing import hash_secret, random_secret
from app.security.principal import OPERATION_DOMAINS
from app.services import audit, backup, clock, faults, jobs, profile as profile_svc, scenario
from app.services.context import Ctx

router = APIRouter(prefix="/console/v1/admin", tags=["admin"])
SCN, SEC = "SCENARIO_ADMIN", "SECURITY_ADMIN"
BP_ACTIONS = {"INITIATE", "APPROVE", "CANCEL", "RESCIND", "REASSIGN", "VIEW"}
DOMAINS = sorted({d for ds in OPERATION_DOMAINS.values() for d in ds} | {"Core Navigation"})


def _clock(ctx: Ctx) -> dict:
    return {k: iso(v) if isinstance(v, datetime) else v for k, v in clock.state(ctx.db, ctx.tenant_id).items()}


# ------------------------------------------------------------------ scenarios / reset / clock
@router.get("/scenarios")
def scenarios(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    runs = ctx.db.execute(select(ScenarioRun).where(ScenarioRun.tenant_id == ctx.tenant_id).order_by(ScenarioRun.id.desc()).limit(20)).scalars()
    return {"fixtures": scenario.list_fixtures(),
            "runs": [{"run_key": r.run_key, "fixture_id": r.fixture_id, "fixture_sha256": r.fixture_sha256, "status": r.status,
                      "started_at": iso(r.started_at), "ended_at": iso(r.ended_at)} for r in runs]}


@router.post("/scenarios/{fixture_id}/seed")
async def seed(fixture_id: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    if not get_settings().allow_reset:
        raise DomainError("SIM-RESET-DISABLED", "Seeding/reset is disabled in this deployment.", 403, kind="permission")
    body = await _json(request)

    def fn():
        run_key = str(body.get("run_key") or f"run-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}")[:64]
        res = scenario.seed(ctx.db, fixture_id, run_key, actor=ctx.actor_ref, tenant_alias=ctx.tenant.tenant_alias)
        return 201, res
    return direct(ctx, "API-CON-A02", fn)


def _reset_token(ctx: Ctx, ts_: int) -> str:
    key = (get_settings().session_pepper + ":reset").encode()
    return f"{ts_}.{hmac.new(key, f'{ctx.tenant_id}:{ctx.actor_ref}:{ts_}'.encode(), hashlib.sha256).hexdigest()[:32]}"


@router.post("/reset")
async def reset(request: Request, ctx: Ctx = Depends(console_ctx)):
    """Two-step: call without confirm_token to receive one (valid 120 s); call again with it to reset (re-seeds the chosen fixture)."""
    require_roles(ctx, SCN)
    if not get_settings().allow_reset:
        raise DomainError("SIM-RESET-DISABLED", "Reset is disabled in this deployment.", 403, kind="permission")
    body = await _json(request)
    tok = body.get("confirm_token")
    if not tok:
        t = int(time.time())
        return {"result_code": "CONFIRMATION_REQUIRED", "confirm_token": _reset_token(ctx, t), "expires_in": 120,
                "warning": f"This deletes all scenario data of tenant {ctx.tenant.tenant_alias} and re-seeds it. Audit history is kept."}
    try:
        t = int(str(tok).split(".")[0])
    except ValueError:
        raise validation("SIM-RESET-TOKEN", "Invalid confirm_token.", "confirm_token")
    if time.time() - t > 120 or not hmac.compare_digest(_reset_token(ctx, t), str(tok)):
        raise validation("SIM-RESET-TOKEN", "confirm_token is invalid or expired.", "confirm_token")

    def fn():
        fixture = body.get("fixture_id") or "planned-manager-v1"
        run_key = str(body.get("run_key") or f"reset-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}")[:64]
        res = scenario.seed(ctx.db, fixture, run_key, actor=ctx.actor_ref, tenant_alias=ctx.tenant.tenant_alias)
        audit.record(ctx, "TENANT_RESET", "TENANT", ctx.tenant.tenant_alias, after={"fixture_id": fixture, "run_key": run_key})
        return 200, res
    return direct(ctx, "API-CON-A03", fn)


@router.get("/clock")
def clock_get(ctx: Ctx = Depends(console_ctx)):
    return _clock(ctx)


@router.post("/clock/advance")
async def clock_advance(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    body = await _json(request)

    def fn():
        d = clock.parse_duration(str(body.get("duration") or ""))
        clock.advance(ctx.db, ctx.tenant_id, d, ctx.actor_ref, str(body.get("reason") or "console advance"))
        jobs.enqueue(ctx.db, "TEMPORAL_SWEEP", {}, tenant_id=ctx.tenant_id)
        ctx.refresh_now()
        audit.record(ctx, "CLOCK_ADVANCED", "CLOCK", ctx.tenant.tenant_alias, after={"duration": body.get("duration")})
        return 200, _clock(ctx)
    return mutate(ctx, request, "API-CON-A05", body, fn, idem_required=True)


@router.post("/clock/set")
async def clock_set(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    body = await _json(request)

    def fn():
        try:
            inst = datetime.fromisoformat(str(body.get("instant") or "").replace("Z", "+00:00"))
        except ValueError:
            raise validation("SIM-VAL-DATE", "instant must be an ISO-8601 instant with offset.", "instant")
        if inst.tzinfo is None:
            raise validation("SIM-VAL-TZ-REQUIRED", "instant must include an offset.", "instant")
        clock.set_to(ctx.db, ctx.tenant_id, inst, ctx.actor_ref, str(body.get("reason") or "console set"))
        jobs.enqueue(ctx.db, "TEMPORAL_SWEEP", {}, tenant_id=ctx.tenant_id)
        ctx.refresh_now()
        audit.record(ctx, "CLOCK_SET", "CLOCK", ctx.tenant.tenant_alias, after={"instant": iso(inst)})
        return 200, _clock(ctx)
    return mutate(ctx, request, "API-CON-A06", body, fn, idem_required=True)


@router.post("/clock/mode")
async def clock_mode(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    body = await _json(request)

    def fn():
        m = body.get("mode")
        if m not in ("REAL", "OFFSET", "FROZEN"):
            raise validation("SIM-VAL-ENUM", "mode must be REAL, OFFSET or FROZEN.", "mode")
        clock.set_mode(ctx.db, ctx.tenant_id, m, ctx.actor_ref, str(body.get("reason") or "console mode"))
        ctx.refresh_now()
        audit.record(ctx, "CLOCK_MODE_SET", "CLOCK", ctx.tenant.tenant_alias, after={"mode": m})
        return 200, _clock(ctx)
    return mutate(ctx, request, "API-CON-A07", body, fn, idem_required=True)


# ------------------------------------------------------------------ tenant profile & BP definitions
@router.get("/tenant-profile")
def profile_get(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    ver, prof = profile_svc.active(ctx.db, ctx.tenant_id)
    versions = ctx.db.execute(select(TenantProfile).where(TenantProfile.tenant_id == ctx.tenant_id).order_by(TenantProfile.version.desc())).scalars()
    return {"active_version": ver, "profile": prof.model_dump(),
            "versions": [{"version": v.version, "active": v.is_active, "created_by": v.created_by, "created_at": iso(v.created_at)} for v in versions]}


@router.put("/tenant-profile")
async def profile_put(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    body = await _json(request)

    def fn():
        if not isinstance(body.get("profile"), dict):
            raise validation("SIM-VAL-REQUIRED", "profile (object) is required.", "profile")
        before = profile_svc.active(ctx.db, ctx.tenant_id)[1].model_dump()
        tp = profile_svc.create_version(ctx.db, ctx.tenant_id, body["profile"], created_by=ctx.actor_ref,
                                        expected_active_version=body.get("expected_active_version"))
        audit.record(ctx, "TENANT_PROFILE_UPDATED", "TENANT_PROFILE", str(tp.version), before=before, after=tp.profile)
        return 200, {"active_version": tp.version, "profile": tp.profile}
    return mutate(ctx, request, "API-CON-A11", body, fn, idem_required=True)


def _def_row(d: BpDefinition) -> dict:
    return {"bp_type": d.bp_type, "name": d.name, "version": d.version, "active": d.is_active, "rescind_allowed": d.rescind_allowed,
            "cancel_allowed": d.cancel_allowed, "auto_complete_allowed": d.auto_complete_allowed,
            "steps": [{"order": s.step_order, "type": s.step_type, "name": s.name, "assignee_rule": s.assignee_rule, "service_action": s.service_action,
                       "due_days": s.due_days, "is_participation": s.is_participation} for s in d.steps]}


@router.get("/bp-definitions")
def defs(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    rows = ctx.db.execute(select(BpDefinition).where(BpDefinition.tenant_id == ctx.tenant_id, BpDefinition.is_active).order_by(BpDefinition.bp_type)).scalars()
    return {"data": [_def_row(d) for d in rows]}


@router.put("/bp-definitions/{bp_type}")
async def def_put(bp_type: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    """New definition version. Existing in-flight events keep their original steps (event steps are copied at creation)."""
    require_roles(ctx, SCN)
    body = await _json(request)

    def fn():
        from app.core.ids import new_wid
        cur = ctx.db.execute(select(BpDefinition).where(BpDefinition.tenant_id == ctx.tenant_id, BpDefinition.bp_type == bp_type,
                                                        BpDefinition.is_active).with_for_update()).scalar_one_or_none()
        if cur is None:
            raise not_found("BP definition", "bp_type")
        steps = body.get("steps")
        if not isinstance(steps, list) or not steps:
            raise validation("SIM-VAL-REQUIRED", "steps (non-empty list) is required.", "steps")
        orders = set()
        for s in steps:
            if s.get("type") not in ("APPROVAL", "TODO", "REVIEW", "SERVICE"):
                raise validation("SIM-VAL-ENUM", "step type must be APPROVAL, TODO, REVIEW or SERVICE.", "steps")
            if s.get("type") == "SERVICE" and s.get("service_action") != "TERMINATE_USER_ACCOUNT":
                raise validation("SIM-VAL-ENUM", "service_action must be TERMINATE_USER_ACCOUNT.", "steps")
            if s.get("type") != "SERVICE" and s.get("assignee_rule") not in ("ROLE:MANAGER", "ROLE:HR_PARTNER"):
                raise validation("SIM-VAL-ENUM", "assignee_rule must be ROLE:MANAGER or ROLE:HR_PARTNER.", "steps")
            if not s.get("order") or s["order"] in orders:
                raise validation("SIM-VAL-ORDER", "each step needs a unique order.", "steps")
            orders.add(s["order"])
        cur.is_active = False
        ctx.db.flush()
        nd = BpDefinition(tenant_id=ctx.tenant_id, wid=new_wid(), bp_type=bp_type, name=cur.name, version=cur.version + 1, is_active=True,
                          rescind_allowed=bool(body.get("rescind_allowed", cur.rescind_allowed)), cancel_allowed=bool(body.get("cancel_allowed", cur.cancel_allowed)),
                          auto_complete_allowed=bool(body.get("auto_complete_allowed", cur.auto_complete_allowed)))
        for s in steps:
            nd.steps.append(BpDefinitionStep(wid=new_wid(), step_order=s["order"], step_type=s["type"], name=str(s.get("name") or s["type"].title())[:200],
                                             assignee_rule=s.get("assignee_rule"), service_action=s.get("service_action"),
                                             due_days=int(s.get("due_days", 2)), is_participation=bool(s.get("is_participation", False))))
        ctx.db.add(nd)
        ctx.db.flush()
        audit.record(ctx, "BP_DEFINITION_UPDATED", "BP_DEFINITION", bp_type, before=_def_row(cur), after=_def_row(nd))
        return 200, _def_row(nd)
    return mutate(ctx, request, "API-CON-A13", body, fn, idem_required=True)


# ------------------------------------------------------------------ OAuth clients & ISUs
def _client_row(c: OAuthClient) -> dict:
    return {"client_id": c.client_id, "isu": c.isu.user_name, "scopes": c.scopes, "token_ttl_seconds": c.token_ttl_seconds, "disabled": c.disabled,
            "secret_rotated_at": iso(c.secret_rotated_at), "created_at": iso(c.created_at)}


SCOPES = {"supportflo.exits.read", "supportflo.workers.read", "supportflo.events.read", "supportflo.tasks.write", "supportflo.sensitive.read"}


def _scopes(v) -> list[str]:
    if not isinstance(v, list) or not v or set(v) - SCOPES:
        raise validation("SIM-VAL-ENUM", f"scopes must be a non-empty subset of {sorted(SCOPES)}.", "scopes")
    return sorted(set(v))


def _isu(ctx: Ctx, name_or_id) -> IntegrationSystemUser:
    q = select(IntegrationSystemUser).where(IntegrationSystemUser.tenant_id == ctx.tenant_id)
    q = q.where(IntegrationSystemUser.id == int(name_or_id)) if str(name_or_id).isdigit() else q.where(IntegrationSystemUser.user_name == str(name_or_id))
    i = ctx.db.execute(q).scalar_one_or_none()
    if i is None:
        raise not_found("ISU", "isu")
    return i


def _client(ctx: Ctx, client_id: str) -> OAuthClient:
    c = ctx.db.execute(select(OAuthClient).where(OAuthClient.client_id == client_id, OAuthClient.tenant_id == ctx.tenant_id)).scalar_one_or_none()
    if c is None:
        raise not_found("OAuth client", "client_id")
    return c


@router.get("/oauth-clients")
def clients(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    rows = ctx.db.execute(select(OAuthClient).where(OAuthClient.tenant_id == ctx.tenant_id).order_by(OAuthClient.id)).scalars()
    return {"data": [_client_row(c) for c in rows]}


@router.post("/oauth-clients")
async def client_create(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        cid = str(body.get("client_id") or "").strip()
        if not cid or len(cid) > 64 or not all(ch.isalnum() or ch in "-_." for ch in cid):
            raise validation("SIM-VAL-CLIENT-ID", "client_id must be 1-64 characters [A-Za-z0-9-_.].", "client_id")
        if ctx.db.execute(select(OAuthClient.id).where(OAuthClient.client_id == cid)).first():
            raise conflict("SIM-CLIENT-ID-TAKEN", "client_id already exists.", "client_id")
        isu = _isu(ctx, body.get("isu"))
        ttl = int(body.get("token_ttl_seconds", 3600))
        if not 300 <= ttl <= 86400:
            raise validation("SIM-VAL-RANGE", "token_ttl_seconds must be 300-86400.", "token_ttl_seconds")
        secret = random_secret(32)
        c = OAuthClient(tenant_id=ctx.tenant_id, client_id=cid, secret_hash=hash_secret(secret), isu_id=isu.id, scopes=_scopes(body.get("scopes")),
                        token_ttl_seconds=ttl)
        ctx.db.add(c)
        ctx.db.flush()
        ctx.db.refresh(c)
        audit.record(ctx, "OAUTH_CLIENT_CREATED", "OAUTH_CLIENT", cid, after={"isu": isu.user_name, "scopes": c.scopes})
        return 201, {**_client_row(c), "client_secret": secret, "secret_notice": "Shown once. Store it securely; it cannot be retrieved again."}
    return mutate(ctx, request, "API-CON-A21", body, fn, idem_required=True)


@router.post("/oauth-clients/{client_id}/rotate-secret")
async def client_rotate(client_id: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        c = _client(ctx, client_id)
        secret = random_secret(32)
        c.secret_hash, c.secret_rotated_at = hash_secret(secret), datetime.now(timezone.utc)
        if body.get("revoke_tokens", True):
            ctx.db.execute(OAuthToken.__table__.update().where(OAuthToken.client_pk == c.id, OAuthToken.revoked_at.is_(None))
                           .values(revoked_at=datetime.now(timezone.utc)))
        audit.record(ctx, "OAUTH_SECRET_ROTATED", "OAUTH_CLIENT", client_id, after={"tokens_revoked": bool(body.get("revoke_tokens", True))})
        return 200, {**_client_row(c), "client_secret": secret, "secret_notice": "Shown once."}
    return mutate(ctx, request, "API-CON-A22", body, fn, idem_required=True)


@router.patch("/oauth-clients/{client_id}")
async def client_update(client_id: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        c = _client(ctx, client_id)
        before = _client_row(c)
        if "scopes" in body:
            c.scopes = _scopes(body["scopes"])
        if "token_ttl_seconds" in body:
            ttl = int(body["token_ttl_seconds"])
            if not 300 <= ttl <= 86400:
                raise validation("SIM-VAL-RANGE", "token_ttl_seconds must be 300-86400.", "token_ttl_seconds")
            c.token_ttl_seconds = ttl
        if "disabled" in body:
            c.disabled = bool(body["disabled"])
            if c.disabled:
                ctx.db.execute(OAuthToken.__table__.update().where(OAuthToken.client_pk == c.id, OAuthToken.revoked_at.is_(None))
                               .values(revoked_at=datetime.now(timezone.utc)))
        ctx.db.flush()
        audit.record(ctx, "OAUTH_CLIENT_UPDATED", "OAUTH_CLIENT", client_id, before=before, after=_client_row(c))
        return 200, _client_row(c)
    return mutate(ctx, request, "API-CON-A23", body, fn, idem_required=True)


def _isu_row(i: IntegrationSystemUser) -> dict:
    return {"id": i.id, "user_name": i.user_name, "disabled": i.disabled, "locked_until": iso(i.locked_until),
            "password_set": bool(i.password_hash), "password_changed_at": iso(i.password_changed_at), "groups": [g.name for g in i.groups]}


@router.get("/isus")
def isus(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    rows = ctx.db.execute(select(IntegrationSystemUser).where(IntegrationSystemUser.tenant_id == ctx.tenant_id).order_by(IntegrationSystemUser.id)).scalars()
    return {"data": [_isu_row(i) for i in rows]}


def _set_groups(ctx: Ctx, isu: IntegrationSystemUser, names) -> None:
    if not isinstance(names, list):
        raise validation("SIM-VAL-REQUIRED", "groups must be a list of security group names.", "groups")
    groups = {g.name: g for g in ctx.db.execute(select(SecurityGroup).where(SecurityGroup.tenant_id == ctx.tenant_id)).scalars()}
    bad = [n for n in names if n not in groups]
    if bad:
        raise validation("SIM-VAL-UNKNOWN-GROUP", f"Unknown security groups {bad}.", "groups")
    ctx.db.execute(delete(IsuSecurityGroup).where(IsuSecurityGroup.isu_id == isu.id))
    for n in names:
        ctx.db.add(IsuSecurityGroup(isu_id=isu.id, group_id=groups[n].id))
    ctx.db.flush()
    ctx.db.expire(isu)


@router.post("/isus")
async def isu_create(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        name = str(body.get("user_name") or "").strip()
        if not name or len(name) > 64 or "@" in name:
            raise validation("SIM-VAL-USER-NAME", "user_name is required (max 64, no '@').", "user_name")
        if ctx.db.execute(select(IntegrationSystemUser.id).where(IntegrationSystemUser.tenant_id == ctx.tenant_id,
                                                                 IntegrationSystemUser.user_name == name)).first():
            raise conflict("SIM-ISU-EXISTS", "ISU already exists.", "user_name")
        pw = random_secret(18)
        isu = IntegrationSystemUser(tenant_id=ctx.tenant_id, user_name=name, password_hash=hash_secret(pw), password_changed_at=datetime.now(timezone.utc))
        ctx.db.add(isu)
        ctx.db.flush()
        _set_groups(ctx, isu, body.get("groups") or [])
        audit.record(ctx, "ISU_CREATED", "ISU", name, after={"groups": body.get("groups") or []})
        return 201, {**_isu_row(isu), "password": pw, "soap_username": f"{name}@{ctx.tenant.tenant_alias}", "secret_notice": "Shown once."}
    return mutate(ctx, request, "API-CON-A25", body, fn, idem_required=True)


@router.post("/isus/{isu_id}/password")
async def isu_password(isu_id: int, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        isu = _isu(ctx, isu_id)
        pw = body.get("password")
        generated = not pw
        if generated:
            pw = random_secret(18)
        elif len(str(pw)) < 16:
            raise validation("SIM-VAL-PASSWORD", "password must be at least 16 characters.", "password")
        isu.password_hash, isu.password_changed_at, isu.failed_logins, isu.locked_until = hash_secret(str(pw)), datetime.now(timezone.utc), 0, None
        audit.record(ctx, "ISU_PASSWORD_SET", "ISU", isu.user_name, after={"generated": generated})
        out = _isu_row(isu)
        if generated:
            out.update(password=pw, secret_notice="Shown once.")
        return 200, out
    return mutate(ctx, request, "API-CON-A26", {"generated": not body.get("password")}, fn, idem_required=True)


@router.patch("/isus/{isu_id}")
async def isu_update(isu_id: int, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        isu = _isu(ctx, isu_id)
        before = _isu_row(isu)
        if "disabled" in body:
            isu.disabled = bool(body["disabled"])
        if "groups" in body:
            _set_groups(ctx, isu, body["groups"])
        if body.get("unlock"):
            isu.locked_until, isu.failed_logins = None, 0
        ctx.db.flush()
        audit.record(ctx, "ISU_UPDATED", "ISU", isu.user_name, before=before, after=_isu_row(isu))
        return 200, _isu_row(isu)
    return mutate(ctx, request, "API-CON-A27", body, fn, idem_required=True)


def _group_row(g: SecurityGroup) -> dict:
    return {"id": g.id, "name": g.name, "type": g.group_type, "constrained_org_ids": g.constrained_org_ids,
            "domains": [{"domain": d.domain_name, "rest_view": d.rest_view, "rest_modify": d.rest_modify, "soap_get": d.soap_get, "soap_put": d.soap_put}
                        for d in g.domain_permissions],
            "bp_permissions": [{"bp_type": b.bp_type, "action": b.action} for b in g.bp_permissions]}


@router.get("/security-groups")
def groups(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    rows = ctx.db.execute(select(SecurityGroup).where(SecurityGroup.tenant_id == ctx.tenant_id).order_by(SecurityGroup.name)).scalars()
    return {"data": [_group_row(g) for g in rows], "known_domains": DOMAINS, "bp_actions": sorted(BP_ACTIONS)}


@router.put("/security-groups/{gid}/permissions")
async def group_perms(gid: int, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        g = ctx.db.get(SecurityGroup, gid)
        if g is None or g.tenant_id != ctx.tenant_id:
            raise not_found("Security group", "id")
        before = _group_row(g)
        doms, bps = body.get("domains") or [], body.get("bp_permissions") or []
        for d in doms:
            if d.get("domain") not in DOMAINS:
                raise validation("SIM-VAL-UNKNOWN-DOMAIN", f"Unknown domain {d.get('domain')}.", "domains")
        for b in bps:
            if b.get("action") not in BP_ACTIONS or b.get("bp_type") not in ("TERMINATION", "END_CONTINGENT_WORKER_CONTRACT", "END_ADDITIONAL_JOB"):
                raise validation("SIM-VAL-ENUM", "Invalid bp permission.", "bp_permissions")
        ctx.db.execute(delete(DomainPermission).where(DomainPermission.group_id == g.id))
        ctx.db.execute(delete(BpPolicyPermission).where(BpPolicyPermission.group_id == g.id))
        for d in doms:
            ctx.db.add(DomainPermission(group_id=g.id, domain_name=d["domain"], rest_view=bool(d.get("rest_view")), rest_modify=bool(d.get("rest_modify")),
                                        soap_get=bool(d.get("soap_get")), soap_put=bool(d.get("soap_put"))))
        for b in bps:
            ctx.db.add(BpPolicyPermission(group_id=g.id, bp_type=b["bp_type"], action=b["action"]))
        ctx.db.flush()
        ctx.db.expire(g)
        audit.record(ctx, "SECURITY_GROUP_PERMISSIONS_UPDATED", "SECURITY_GROUP", g.name, before=before, after=_group_row(g))
        return 200, _group_row(g)
    return mutate(ctx, request, "API-CON-A29", body, fn, idem_required=True)


# ------------------------------------------------------------------ console users
def _user_row(u: ConsoleUser) -> dict:
    return {"id": u.id, "username": u.username, "display_name": u.display_name, "roles": u.roles, "tenant_ids": u.tenant_ids,
            "worker_number": u.worker_number, "disabled": u.disabled, "must_change_password": u.must_change_password,
            "locked_until": iso(u.locked_until), "created_at": iso(u.created_at)}


def _roles(v) -> list[str]:
    if not isinstance(v, list) or not v or set(v) - console_auth.ROLES:
        raise validation("SIM-VAL-ENUM", f"roles must be a non-empty subset of {sorted(console_auth.ROLES)}.", "roles")
    return sorted(set(v))


@router.get("/users")
def users(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    return {"data": [_user_row(u) for u in ctx.db.execute(select(ConsoleUser).order_by(ConsoleUser.id)).scalars()]}


@router.post("/users")
async def user_create(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        name = str(body.get("username") or "").strip()
        if not name or len(name) > 128:
            raise validation("SIM-VAL-REQUIRED", "username is required.", "username")
        if ctx.db.execute(select(ConsoleUser.id).where(ConsoleUser.username == name)).first():
            raise conflict("SIM-USER-EXISTS", "username already exists.", "username")
        pw = random_secret(12)
        u = ConsoleUser(username=name, display_name=str(body.get("display_name") or name)[:200], password_hash=hash_secret(pw),
                        roles=_roles(body.get("roles")), tenant_ids=[ctx.tenant_id], worker_number=body.get("worker_number"), must_change_password=True)
        ctx.db.add(u)
        ctx.db.flush()
        audit.record(ctx, "CONSOLE_USER_CREATED", "CONSOLE_USER", name, after={"roles": u.roles})
        return 201, {**_user_row(u), "password": pw, "secret_notice": "Temporary password, shown once."}
    return mutate(ctx, request, "API-CON-A31", body, fn, idem_required=True)


@router.patch("/users/{uid}")
async def user_update(uid: int, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        u = ctx.db.get(ConsoleUser, uid)
        if u is None:
            raise not_found("Console user", "id")
        before = _user_row(u)
        out = {}
        if "roles" in body:
            u.roles = _roles(body["roles"])
        if "disabled" in body:
            if u.id == ctx.user.id and body["disabled"]:  # type: ignore[attr-defined]
                raise validation("SIM-SELF-DISABLE", "You cannot disable your own account.", "disabled")
            u.disabled = bool(body["disabled"])
        if "worker_number" in body:
            u.worker_number = body["worker_number"] or None
        if body.get("reset_password"):
            pw = random_secret(12)
            u.password_hash, u.must_change_password, u.failed_logins, u.locked_until = hash_secret(pw), True, 0, None
            out = {"password": pw, "secret_notice": "Temporary password, shown once."}
        ctx.db.flush()
        audit.record(ctx, "CONSOLE_USER_UPDATED", "CONSOLE_USER", u.username, before=before, after=_user_row(u))
        return 200, {**_user_row(u), **out}
    return mutate(ctx, request, "API-CON-A32", {k: v for k, v in body.items()}, fn, idem_required=True)


# ------------------------------------------------------------------ fault rules
def _rule_row(r: FaultRule) -> dict:
    return {"id": r.id, "scenario_key": r.scenario_key, "surface": r.surface, "operation": r.operation, "target_match": r.target_match,
            "occurrence": r.occurrence, "every": r.every, "mode": r.mode, "params": r.params, "enabled": r.enabled, "match_count": r.match_count,
            "fired_count": r.fired_count, "created_at": iso(r.created_at)}


def _check_rule(body: dict) -> None:
    if body.get("surface") not in faults.SURFACES:
        raise validation("SIM-VAL-ENUM", f"surface must be one of {faults.SURFACES}.", "surface")
    if body.get("mode") not in faults.MODES:
        raise validation("SIM-VAL-ENUM", f"mode must be one of {faults.MODES}.", "mode")
    if not body.get("operation"):
        raise validation("SIM-VAL-REQUIRED", "operation is required ('*' for any).", "operation")
    params = body.get("params") or {}
    window = {}
    for k in faults.WINDOW_PARAMS:
        if params.get(k):
            try:
                window[k] = faults.parse_window_instant(params[k])
            except (ValueError, TypeError):
                raise validation("SIM-VAL-DATE", f"params.{k} must be an ISO-8601 instant with a UTC offset.", f"params.{k}")
    if len(window) == 2 and window["active_from_logical"] >= window["active_until_logical"]:
        raise validation("SIM-VAL-WINDOW", "params.active_from_logical must be before params.active_until_logical.", "params")


@router.get("/fault-rules")
def rules(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    rows = ctx.db.execute(select(FaultRule).where(FaultRule.tenant_id == ctx.tenant_id).order_by(FaultRule.id)).scalars()
    return {"data": [_rule_row(r) for r in rows], "surfaces": faults.SURFACES, "modes": faults.MODES}


@router.post("/fault-rules")
async def rule_create(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    if not get_settings().allow_faults:
        raise DomainError("SIM-FAULTS-DISABLED", "Fault injection is disabled in this deployment.", 403, kind="permission")
    body = await _json(request)

    def fn():
        _check_rule(body)
        r = FaultRule(tenant_id=ctx.tenant_id, scenario_key=body.get("scenario_key"), surface=body["surface"], operation=str(body["operation"])[:64],
                      target_match=body.get("target_match") or {}, occurrence=body.get("occurrence"), every=bool(body.get("every")),
                      mode=body["mode"], params=body.get("params") or {}, enabled=bool(body.get("enabled", True)))
        ctx.db.add(r)
        ctx.db.flush()
        audit.record(ctx, "FAULT_RULE_CREATED", "FAULT_RULE", str(r.id), after=_rule_row(r))
        return 201, _rule_row(r)
    return mutate(ctx, request, "API-CON-A41", body, fn, idem_required=True)


def _rule(ctx: Ctx, rid: int) -> FaultRule:
    r = ctx.db.get(FaultRule, rid)
    if r is None or r.tenant_id != ctx.tenant_id:
        raise not_found("Fault rule", "id")
    return r


@router.patch("/fault-rules/{rid}")
async def rule_update(rid: int, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)
    body = await _json(request)

    def fn():
        r = _rule(ctx, rid)
        before = _rule_row(r)
        merged = {**before, **body}
        _check_rule(merged)
        for k in ("scenario_key", "surface", "operation", "target_match", "occurrence", "every", "mode", "params", "enabled"):
            if k in body:
                setattr(r, k, body[k])
        if body.get("reset_counters"):
            r.match_count, r.fired_count = 0, 0
        ctx.db.flush()
        audit.record(ctx, "FAULT_RULE_UPDATED", "FAULT_RULE", str(r.id), before=before, after=_rule_row(r))
        return 200, _rule_row(r)
    return mutate(ctx, request, "API-CON-A42", body, fn, idem_required=True)


@router.delete("/fault-rules/{rid}")
def rule_delete(rid: int, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN)

    def fn():
        r = _rule(ctx, rid)
        audit.record(ctx, "FAULT_RULE_DELETED", "FAULT_RULE", str(r.id), before=_rule_row(r))
        ctx.db.delete(r)
        return 200, {"result_code": "COMPLETED", "id": rid}
    return mutate(ctx, request, "API-CON-A43", {"id": rid}, fn, idem_required=True)


@router.get("/fault-log")
def fault_log(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN, "AUDITOR")
    rows = ctx.db.execute(select(FaultInjectionLog).where(FaultInjectionLog.tenant_id == ctx.tenant_id).order_by(FaultInjectionLog.id.desc()).limit(500)).scalars()
    return {"data": [{"id": f.id, "rule_id": f.rule_id, "request_id": f.request_id, "operation": f.operation, "mode": f.mode,
                      "logical_at": iso(f.logical_at), "recorded_at": iso(f.recorded_at)} for f in rows]}


# ------------------------------------------------------------------ system
@router.get("/system/health")
def sys_health(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN, SEC)
    depth = ctx.db.execute(select(Job.queue, func.count()).where(Job.status == "PENDING").group_by(Job.queue)).all()
    failed = ctx.db.execute(select(func.count()).select_from(Job).where(Job.status == "FAILED")).scalar()
    hb = ctx.db.execute(text("SELECT max(updated_at) FROM jobs WHERE status IN ('DONE','FAILED')")).scalar()
    return {"database": "ok", "queue_depth": {q: n for q, n in depth}, "failed_jobs": failed, "last_job_completed_at": iso(hb),
            "mode": get_settings().mode, "qa_api_enabled": get_settings().qa_api_enabled}


@router.get("/system/database")
def sys_db(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SCN, SEC)
    from app.core.migrations import expected_head
    head = ctx.db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    size = ctx.db.execute(text("SELECT pg_database_size(current_database())")).scalar()
    backups = backup.list_backups()
    return {"migration_head": head, "expected_head": expected_head(), "size_bytes": size, "backups": backups[:10],
            "last_backup": backups[0] if backups else None, "pg_dump_available": backup.available()}


@router.post("/system/backups")
async def sys_backup(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, SEC)
    body = await _json(request)

    def fn():
        if not backup.available():
            raise DomainError("SIM-BACKUP-UNAVAILABLE", "pg_dump is not available in this runtime; use scripts/backup.sh.", 409, kind="conflict")
        j = jobs.enqueue(ctx.db, "BACKUP", {"label": str(body.get("label") or "manual")}, tenant_id=None, max_attempts=1)
        audit.record(ctx, "BACKUP_QUEUED", "JOB", str(j.id))
        return 202, {"result_code": "ACCEPTED", "job_id": j.id}
    return mutate(ctx, request, "API-CON-A52", body, fn, idem_required=True)
