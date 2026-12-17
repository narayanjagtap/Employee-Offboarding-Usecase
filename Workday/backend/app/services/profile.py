"""Tenant Simulation Profile (versioned). Demo defaults are NOT universal Workday defaults."""
import copy

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.errors import conflict
from app.models import TenantProfile


class OAuthProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accept_basic_client_auth: bool = True
    accept_body_client_auth: bool = False


class BulkProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_size: int = Field(25, ge=1, le=500)
    item_delay_ms: int = Field(0, ge=0, le=60000)
    systemic_failure_pause_threshold: int = Field(5, ge=1, le=1000)


class TenantProfileV1(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile_name: str = "demo-enterprise default (simulated tenant configuration)"
    terminate_user_account_step: str = Field("INCLUDED", pattern="^(INCLUDED|NOT_INCLUDED)$")
    terminate_user_account_mode: str = Field("SET_EXPIRATION", pattern="^(SET_EXPIRATION|DISABLE_IMMEDIATELY)$")
    termination_approvals: list[str] = Field(default_factory=lambda: ["MANAGER", "HR_PARTNER"])
    multiple_jobs_enabled: bool = True
    event_delivery_mode: str = Field("IMMEDIATE", pattern="^(IMMEDIATE|ORCHESTRATE_DELAY|STATUS_CHANGE_SCHEDULED)$")
    orchestrate_delay_seconds: int = Field(0, ge=0, le=86400)
    status_change_delay_seconds: int = Field(900, ge=0, le=86400)
    soap_dedupe_on_external_request_id: bool = False
    soap_datetime_zone: str = "America/Los_Angeles"
    backdate_warning_days: int = Field(30, ge=0, le=3650)
    exit_id_prefix: str = "exit"
    event_id_prefix: str = "HR-APP-"
    raas_available: bool = False
    integration_triggers: list[str] = Field(default_factory=lambda: ["WEBHOOK", "POLL"])
    oauth: OAuthProfile = Field(default_factory=OAuthProfile)
    bulk: BulkProfile = Field(default_factory=BulkProfile)
    tzdata_version: str = "2024.2"


DEFAULT_PROFILE = TenantProfileV1().model_dump()


def active(db, tenant_id: int) -> tuple[int, TenantProfileV1]:
    row = db.execute(select(TenantProfile).where(TenantProfile.tenant_id == tenant_id, TenantProfile.is_active)).scalar_one_or_none()
    if row is None:
        return 0, TenantProfileV1()
    return row.version, TenantProfileV1.model_validate(row.profile)


def create_version(db, tenant_id: int, data: dict, created_by: str, expected_active_version: int | None = None) -> TenantProfile:
    current = db.execute(select(TenantProfile).where(TenantProfile.tenant_id == tenant_id, TenantProfile.is_active)
                         .with_for_update()).scalar_one_or_none()
    cur_version = current.version if current else 0
    if expected_active_version is not None and expected_active_version != cur_version:
        raise conflict("SIM-CONFLICT-STALE", f"Active profile version is {cur_version}, not {expected_active_version}.")
    merged = copy.deepcopy(current.profile if current else DEFAULT_PROFILE)
    for k, v in data.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k].update(v)
        else:
            merged[k] = v
    validated = TenantProfileV1.model_validate(merged).model_dump()
    max_v = db.execute(select(TenantProfile.version).where(TenantProfile.tenant_id == tenant_id).order_by(TenantProfile.version.desc())).first()
    if current:
        current.is_active = False
        db.flush()
    row = TenantProfile(tenant_id=tenant_id, version=(max_v[0] if max_v else 0) + 1, is_active=True, profile=validated, created_by=created_by)
    db.add(row)
    db.flush()
    return row
