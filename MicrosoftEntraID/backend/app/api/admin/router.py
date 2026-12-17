"""Isolated Admin control plane endpoints (/_admin/*)."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Body, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin_key
from app.core import database as core_database
from app.core.database import get_db
from app.core.errors import CanonicalSimulatorError
from app.core.faults import ALLOWED_FAULT_MODES
from app.domains.fixture_service import (
    DEFAULT_CLOCK_NOW,
    RAHUL_ACCOUNT_ID,
    TENANT_CONTOSO_ID,
    seed_full_scenario,
)
from app.models.audit import SignInTelemetryEvent
from app.models.foundation import FaultRule, ScenarioClock, ScenarioFixture, Tenant, TenantCapabilityProfile
from app.models.identity import UserAccount

router = APIRouter(prefix="/_admin", tags=["AdminAndQA"])


class ScenarioControlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_id: str = "default"
    force: bool = False
    active_lock: bool = False


class ClockUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str = TENANT_CONTOSO_ID
    logical_now: datetime | None = None
    advance_seconds: int = 0
    advance_hours: int = 0
    advance_days: int = 0
    clock_mode: str = "scenario"


class FaultRuleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_name: str
    target_account_id: str | None = None
    occurrence_no: int = 1
    fault_mode: str
    retry_after_seconds: int | None = None
    delay_seconds: int | None = None
    is_active: bool = True


class FaultsConfigRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str = TENANT_CONTOSO_ID
    scenario_id: str = "default"
    replace_existing: bool = True
    rules: list[FaultRuleInput] = Field(default_factory=list)


class CapabilityUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str = TENANT_CONTOSO_ID
    pim_directory_roles: bool | None = None
    sign_in_telemetry: bool | None = None
    audit_read: bool | None = None
    deleted_account_read: bool | None = None


class DriftInjectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str = TENANT_CONTOSO_ID
    account_id: str = RAHUL_ACCOUNT_ID
    mode: str
    principal_name: str | None = None


def _check_reset_lock(db, tenant_id: str, force: bool) -> None:
    locked = db.scalar(
        select(ScenarioFixture).where(
            ScenarioFixture.tenant_id == tenant_id,
            ScenarioFixture.active_lock.is_(True),
        )
    )
    if locked is not None and not force:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_409_CONFLICT,
            canonical_status="CONFLICT",
            message_code="SCENARIO_ACTIVE_LOCKED",
            detail="Active scenario lock is set; pass force=true to override seed/reset.",
            error_provenance="SF-CANONICAL",
        )


@router.get("/state", operation_id="adminGetState")
def admin_get_state(
    _admin: str = Depends(require_admin_key),
    db: Session = Depends(get_db),
) -> dict:
    """Inspect current Demo Admin state: tenants, logical clocks, capability flags, fixture lock, and fault rules."""
    tenants = list(db.scalars(select(Tenant).order_by(Tenant.slug.asc())))
    clocks = {c.tenant_id: c for c in db.scalars(select(ScenarioClock))}
    caps = {c.tenant_id: c for c in db.scalars(select(TenantCapabilityProfile))}
    fixtures = list(db.scalars(select(ScenarioFixture).order_by(ScenarioFixture.seeded_at.desc())))
    rules = list(db.scalars(select(FaultRule).order_by(FaultRule.operation_name.asc(), FaultRule.occurrence_no.asc())))

    tenant_items = []
    for t in tenants:
        clk = clocks.get(t.tenant_id)
        cap = caps.get(t.tenant_id)
        t_fix = [f for f in fixtures if f.tenant_id == t.tenant_id]
        latest_fix = t_fix[0] if t_fix else None
        tenant_items.append(
            {
                "tenant_id": t.tenant_id,
                "slug": t.slug,
                "display_name": t.display_name,
                "primary_domain": t.primary_domain,
                "status": t.status,
                "clock": {
                    "scenario_id": clk.scenario_id,
                    "clock_mode": clk.clock_mode,
                    "logical_now": clk.logical_now.isoformat(),
                    "updated_at": clk.updated_at.isoformat(),
                }
                if clk
                else None,
                "capabilities": {
                    "pim_directory_roles": cap.pim_directory_roles,
                    "sign_in_telemetry": cap.sign_in_telemetry,
                    "audit_read": cap.audit_read,
                    "deleted_account_read": cap.deleted_account_read,
                }
                if cap
                else None,
                "fixture": {
                    "scenario_id": latest_fix.scenario_id,
                    "seed_version": latest_fix.seed_version,
                    "seeded_at": latest_fix.seeded_at.isoformat(),
                    "active_lock": latest_fix.active_lock,
                }
                if latest_fix
                else None,
            }
        )

    return {
        "tenants": tenant_items,
        "fault_rules": [
            {
                "rule_id": r.rule_id,
                "tenant_id": r.tenant_id,
                "scenario_id": r.scenario_id,
                "operation_name": r.operation_name,
                "target_account_id": r.target_account_id,
                "occurrence_no": r.occurrence_no,
                "trigger_count": r.trigger_count,
                "fault_mode": r.fault_mode,
                "retry_after_seconds": r.retry_after_seconds,
                "delay_seconds": r.delay_seconds,
                "is_active": r.is_active,
            }
            for r in rules
        ],
    }


@router.post("/scenarios/seed", operation_id="adminSeedScenario")
def admin_seed_scenario(
    body: ScenarioControlRequest | None = Body(default=None),
    _admin: str = Depends(require_admin_key),
) -> dict:
    """Seed deterministic Rahul Mehta EMP-10482, decoy EMP-10483, guests, PIM, and MFA fixtures."""
    req = body or ScenarioControlRequest()

    def _op(db):
        _check_reset_lock(db, TENANT_CONTOSO_ID, req.force)
        result = seed_full_scenario(db, scenario_id=req.scenario_id)
        if req.active_lock:
            fix = db.scalar(select(ScenarioFixture).where(ScenarioFixture.tenant_id == TENANT_CONTOSO_ID))
            if fix:
                fix.active_lock = True
                db.flush()
        result["active_lock"] = req.active_lock
        return result

    return core_database.run_in_immediate_tx(core_database.SessionLocal, _op)


@router.post("/scenarios/reset", operation_id="adminResetScenario")
def admin_reset_scenario(
    body: ScenarioControlRequest | None = Body(default=None),
    _admin: str = Depends(require_admin_key),
) -> dict:
    """Reset isolated scenario state cleanly back to deterministic baseline."""
    req = body or ScenarioControlRequest()

    def _op(db):
        _check_reset_lock(db, TENANT_CONTOSO_ID, req.force)
        result = seed_full_scenario(db, scenario_id=req.scenario_id)
        result["reset"] = True
        return result

    return core_database.run_in_immediate_tx(core_database.SessionLocal, _op)


@router.put("/clock", operation_id="adminUpdateClock")
def admin_update_clock(
    body: ClockUpdateRequest,
    _admin: str = Depends(require_admin_key),
) -> dict:
    """Advance or set logical scenario demo clock (+notice, T0, +24h, +7d, +30d)."""

    def _op(db):
        clk = db.get(ScenarioClock, body.tenant_id)
        if clk is None:
            raise CanonicalSimulatorError(
                http_status=status.HTTP_404_NOT_FOUND,
                canonical_status="NOT_FOUND",
                message_code="TENANT_CLOCK_NOT_FOUND",
                detail=f"Clock not found for tenant '{body.tenant_id}'.",
            )
        if body.logical_now is not None:
            new_now = body.logical_now
        else:
            new_now = clk.logical_now + timedelta(
                seconds=body.advance_seconds,
                hours=body.advance_hours,
                days=body.advance_days,
            )
        clk.logical_now = new_now
        clk.clock_mode = body.clock_mode
        clk.updated_at = datetime.now(timezone.utc)
        db.flush()
        return {
            "tenant_id": clk.tenant_id,
            "scenario_id": clk.scenario_id,
            "clock_mode": clk.clock_mode,
            "logical_now": clk.logical_now.isoformat(),
        }

    return core_database.run_in_immediate_tx(core_database.SessionLocal, _op)


@router.put("/faults", operation_id="adminConfigureFaults")
def admin_configure_faults(
    body: FaultsConfigRequest,
    _admin: str = Depends(require_admin_key),
) -> dict:
    """Configure deterministic Section 14.5 fault-injection rules."""
    unknown = sorted({r.fault_mode for r in body.rules if r.fault_mode not in ALLOWED_FAULT_MODES})
    if unknown:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            canonical_status="POLICY_BLOCKED",
            message_code="UNSUPPORTED_FAULT_MODE",
            detail=f"Unsupported fault_mode(s): {', '.join(unknown)}. Allowed: {', '.join(ALLOWED_FAULT_MODES)}.",
            error_provenance="SF-CANONICAL",
        )

    def _op(db):
        if body.replace_existing:
            existing = list(db.scalars(select(FaultRule).where(FaultRule.tenant_id == body.tenant_id)))
            for row in existing:
                db.delete(row)
            db.flush()
        created_ids: list[str] = []
        for r in body.rules:
            row = FaultRule(
                rule_id=str(uuid.uuid4()),
                tenant_id=body.tenant_id,
                scenario_id=body.scenario_id,
                operation_name=r.operation_name,
                target_account_id=r.target_account_id,
                occurrence_no=r.occurrence_no,
                fault_mode=r.fault_mode,
                retry_after_seconds=r.retry_after_seconds,
                delay_seconds=r.delay_seconds,
                is_active=r.is_active,
            )
            db.add(row)
            created_ids.append(row.rule_id)
        db.flush()
        return {"tenant_id": body.tenant_id, "configured_rules": len(created_ids), "rule_ids": created_ids}

    return core_database.run_in_immediate_tx(core_database.SessionLocal, _op)


@router.put("/capabilities", operation_id="adminUpdateCapabilities")
def admin_update_capabilities(
    body: CapabilityUpdateRequest,
    _admin: str = Depends(require_admin_key),
) -> dict:
    """Configure DEC-03 synthetic tenant capability profile flags."""

    def _op(db):
        cap = db.get(TenantCapabilityProfile, body.tenant_id)
        if cap is None:
            raise CanonicalSimulatorError(
                http_status=status.HTTP_404_NOT_FOUND,
                canonical_status="NOT_FOUND",
                message_code="CAPABILITY_PROFILE_NOT_FOUND",
                detail=f"Capability profile missing for tenant '{body.tenant_id}'.",
            )
        for field in ("pim_directory_roles", "sign_in_telemetry", "audit_read", "deleted_account_read"):
            val = getattr(body, field)
            if val is not None:
                setattr(cap, field, val)
        cap.updated_at = datetime.now(timezone.utc)
        db.flush()
        return {
            "tenant_id": cap.tenant_id,
            "pim_directory_roles": cap.pim_directory_roles,
            "sign_in_telemetry": cap.sign_in_telemetry,
            "audit_read": cap.audit_read,
            "deleted_account_read": cap.deleted_account_read,
        }

    return core_database.run_in_immediate_tx(core_database.SessionLocal, _op)


@router.post("/scenarios/reconcile-drift", operation_id="adminInjectReconcileDrift")
def admin_inject_reconcile_drift(
    body: DriftInjectionRequest,
    _admin: str = Depends(require_admin_key),
) -> dict:
    """Inject post-T0 hybrid AD resync, recreated account, or anomalous sign-in telemetry for +24h/+7d/+30d checks."""

    def _op(db):
        clk = db.get(ScenarioClock, body.tenant_id)
        now = clk.logical_now if clk else DEFAULT_CLOCK_NOW
        if body.mode == "ad_sync_reenable":
            acc = db.get(UserAccount, body.account_id)
            if acc is None or acc.tenant_id != body.tenant_id:
                raise CanonicalSimulatorError(
                    http_status=404, canonical_status="NOT_FOUND", message_code="ACCOUNT_NOT_FOUND", detail="Account missing in specified tenant"
                )
            acc.sign_in_allowed = True
            acc.sign_in_effective_at = now
            acc.version += 1
            db.flush()
            return {"mode": body.mode, "account_id": acc.account_id, "sign_in_allowed": True}
        if body.mode == "recreated_account":
            src = db.get(UserAccount, body.account_id)
            if src is None or src.tenant_id != body.tenant_id:
                raise CanonicalSimulatorError(
                    http_status=404, canonical_status="NOT_FOUND", message_code="ACCOUNT_NOT_FOUND", detail="Account missing in specified tenant"
                )
            new_id = str(uuid.uuid4())
            dup = UserAccount(
                account_id=new_id,
                tenant_id=body.tenant_id,
                worker_id=src.worker_id,
                user_principal_name=body.principal_name or f"recreated.{src.user_principal_name}",
                display_name=f"{src.display_name} (Recreated)",
                mail=src.mail,
                user_type=src.user_type,
                on_premises_sync_enabled=src.on_premises_sync_enabled,
                sign_in_allowed=True,
                sign_in_sessions_valid_from=now,
                lifecycle_state="active",
                version=1,
            )
            db.add(dup)
            db.flush()
            return {"mode": body.mode, "recreated_account_id": new_id, "worker_id": src.worker_id}
        if body.mode == "post_t0_signin":
            acc = db.get(UserAccount, body.account_id)
            if acc is None or acc.tenant_id != body.tenant_id:
                raise CanonicalSimulatorError(
                    http_status=404, canonical_status="NOT_FOUND", message_code="ACCOUNT_NOT_FOUND", detail="Account missing in specified tenant"
                )
            evt = SignInTelemetryEvent(
                signin_id=str(uuid.uuid4()),
                tenant_id=body.tenant_id,
                account_id=acc.account_id,
                principal_name_logged=body.principal_name or acc.user_principal_name,
                app_display_name="Microsoft Graph Command Line Tools",
                ip_address="203.0.113.99",
                status_error_code=50057,
                failure_reason="User account is disabled. The account has been blocked by SupportFlo offboarding.",
                created_at=now,
            )
            db.add(evt)
            db.flush()
            return {"mode": body.mode, "signin_id": evt.signin_id, "created_at": now.isoformat()}
        raise CanonicalSimulatorError(
            http_status=400,
            canonical_status="POLICY_BLOCKED",
            message_code="UNSUPPORTED_DRIFT_MODE",
            detail=f"Unknown drift mode '{body.mode}'.",
        )

    return core_database.run_in_immediate_tx(core_database.SessionLocal, _op)
