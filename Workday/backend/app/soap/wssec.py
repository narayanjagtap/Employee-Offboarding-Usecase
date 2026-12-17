"""WS-Security UsernameToken (PasswordText) authentication for SOAP; Bearer token alternative."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import IntegrationSystemUser, Tenant
from app.security import oauth, principal as psvc
from app.security.hashing import verify_secret
from app.services import audit
from app.soap.xml import PW_TEXT, WSSE, SoapFault

MAX_FAILS, LOCK_MIN = 10, 15


def authenticate(db, envelope, tenant_alias: str, auth_header: str | None, request_id: str) -> tuple[Tenant, psvc.RuntimePrincipal]:
    if auth_header and auth_header.startswith("Bearer "):
        res = oauth.authenticate_bearer(db, auth_header)
        if res is None or res[0].tenant_alias != tenant_alias:
            raise SoapFault("SOAP-ENV:Client.authenticationError", "invalid username or password")
        return res
    hdr = envelope.find("{http://schemas.xmlsoap.org/soap/envelope/}Header")
    tok = None if hdr is None else hdr.find(f"{{{WSSE}}}Security/{{{WSSE}}}UsernameToken")
    if tok is None:
        raise SoapFault("SOAP-ENV:Client.authenticationError", "invalid username or password")
    user_el, pw_el = tok.find(f"{{{WSSE}}}Username"), tok.find(f"{{{WSSE}}}Password")
    username = (user_el.text or "").strip() if user_el is not None else ""
    if pw_el is None:
        raise SoapFault("SOAP-ENV:Client.authenticationError", "invalid username or password")
    ptype = pw_el.get("Type")
    if ptype and ptype != PW_TEXT:
        raise SoapFault("SOAP-ENV:Client.validationError", "PasswordDigest is not supported.",
                        [{"Message": "Only wsse:Password Type=PasswordText is supported.", "Code": "SIM-WSSE-DIGEST-UNSUPPORTED"}])
    if "@" not in username:
        raise SoapFault("SOAP-ENV:Server.error", "Customer id was not specified",
                        processing={"Detail_Message": "Customer id was not specified", "Code": "SIM-WSSE-NO-TENANT"})
    isu_name, _, ten = username.rpartition("@")
    tenant = db.execute(select(Tenant).where(Tenant.tenant_alias == ten)).scalar_one_or_none()
    isu = None
    if tenant is not None and ten == tenant_alias:
        isu = db.execute(select(IntegrationSystemUser).where(IntegrationSystemUser.tenant_id == tenant.id,
                                                             IntegrationSystemUser.user_name == isu_name)).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    locked = isu is not None and isu.locked_until is not None and isu.locked_until > now
    ok = verify_secret(isu.password_hash if isu else None, pw_el.text or "")
    if not ok or isu is None or isu.disabled or locked or tenant.status != "ACTIVE":
        if isu is not None and not ok:
            isu.failed_logins += 1
            if isu.failed_logins >= MAX_FAILS:
                isu.locked_until, isu.failed_logins = now + timedelta(minutes=LOCK_MIN), 0
            db.commit()
        audit.record_independent(tenant_id=tenant.id if tenant else None, actor_type="ISU", actor_ref=username[:64], surface="SOAP",
                                 action="SOAP_AUTH_DENIED", outcome="DENIED", request_id=request_id)
        raise SoapFault("SOAP-ENV:Client.authenticationError", "invalid username or password")
    if isu.failed_logins:
        isu.failed_logins = 0
        db.commit()
    full = oauth.load_isu(db, isu.id)
    return tenant, psvc.build(full, None, set())
