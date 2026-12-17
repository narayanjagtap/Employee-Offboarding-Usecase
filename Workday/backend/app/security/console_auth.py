"""Console session authentication: Argon2id passwords, opaque session cookie (HMAC-peppered digest stored), CSRF token, lockout."""
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import get_settings
from app.core.errors import DomainError
from app.models import ConsoleSession, ConsoleUser
from app.security.hashing import hash_secret, session_digest, verify_secret
from app.services import audit

COOKIE = "wdsim_session"
ROLES = {"HR_PARTNER", "HR_ADMIN", "MANAGER_PROXY", "VIEWER", "AUDITOR", "INTEGRATION_ADMIN", "SECURITY_ADMIN", "SCENARIO_ADMIN"}
MAX_FAILS, LOCK_MIN = 5, 15


def _unauth(msg="Authentication required."):
    return DomainError("SIM-UNAUTHENTICATED", msg, 401, kind="auth", result_code="PERMISSION_DENIED")


def login(db, username: str, password: str, request_id: str, client_ip: str) -> tuple[ConsoleUser, str, str]:
    now = datetime.now(timezone.utc)
    user = db.execute(select(ConsoleUser).where(ConsoleUser.username == username)).scalar_one_or_none()
    if user and user.locked_until and user.locked_until > now:
        verify_secret(None, password)
        audit.record_independent(tenant_id=None, actor_type="CONSOLE_USER", actor_ref=username[:64], surface="CONSOLE", action="LOGIN_DENIED",
                                 outcome="DENIED", request_id=request_id, after={"reason": "locked", "ip": client_ip})
        raise DomainError("SIM-ACCOUNT-LOCKED", "Too many failed sign-in attempts. Try again later.", 423, kind="auth")
    ok = verify_secret(user.password_hash if user else None, password)
    if not ok or user is None or user.disabled:
        if user is not None:
            user.failed_logins += 1
            if user.failed_logins >= MAX_FAILS:
                user.locked_until, user.failed_logins = now + timedelta(minutes=LOCK_MIN), 0
            db.commit()
        audit.record_independent(tenant_id=None, actor_type="CONSOLE_USER", actor_ref=username[:64], surface="CONSOLE", action="LOGIN_DENIED",
                                 outcome="DENIED", request_id=request_id, after={"ip": client_ip})
        raise _unauth("Invalid username or password.")
    user.failed_logins, user.locked_until = 0, None
    sid, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    s = get_settings()
    db.add(ConsoleSession(session_sha256=session_digest(sid), csrf_sha256=session_digest(csrf), user_id=user.id, last_seen_at=now,
                          expires_at=now + timedelta(hours=s.session_absolute_hours)))
    audit.write(db, tenant_id=None, logical_at=now, actor_type="CONSOLE_USER", actor_ref=user.username, surface="CONSOLE", action="LOGIN",
                outcome="SUCCESS", request_id=request_id, after={"ip": client_ip})
    db.commit()
    return user, sid, csrf


def session_for(db, sid: str | None) -> ConsoleSession | None:
    if not sid or len(sid) > 200:
        return None
    sess = db.execute(select(ConsoleSession).where(ConsoleSession.session_sha256 == session_digest(sid))).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    s = get_settings()
    if sess is None or sess.revoked_at or sess.expires_at <= now or sess.last_seen_at < now - timedelta(minutes=s.session_idle_minutes):
        return None
    user = db.get(ConsoleUser, sess.user_id)
    if user is None or user.disabled:
        return None
    if (now - sess.last_seen_at).total_seconds() > 30:
        sess.last_seen_at = now
        db.commit()
    return sess


def check_csrf(sess: ConsoleSession, token: str | None) -> None:
    if not token or not secrets.compare_digest(session_digest(token), sess.csrf_sha256):
        raise DomainError("SIM-CSRF-INVALID", "Missing or invalid CSRF token.", 403, kind="permission")


def rotate_csrf(db, sess: ConsoleSession) -> str:
    csrf = secrets.token_urlsafe(24)
    sess.csrf_sha256 = session_digest(csrf)
    db.commit()
    return csrf


def logout(db, sess: ConsoleSession, request_id: str) -> None:
    sess.revoked_at = datetime.now(timezone.utc)
    audit.write(db, tenant_id=None, logical_at=sess.revoked_at, actor_type="CONSOLE_USER", actor_ref=sess.user.username, surface="CONSOLE",
                action="LOGOUT", outcome="SUCCESS", request_id=request_id)
    db.commit()


def ensure_bootstrap_admin(db) -> str | None:
    """Create the 'admin' console user with all admin roles if no console user exists. Returns the generated password (dev only)."""
    if db.execute(select(ConsoleUser.id).limit(1)).first():
        return None
    s = get_settings()
    pw = s.bootstrap_admin_password or secrets.token_urlsafe(12)
    db.add(ConsoleUser(username="admin", display_name="Bootstrap Administrator", password_hash=hash_secret(pw),
                       roles=["SCENARIO_ADMIN", "SECURITY_ADMIN", "HR_ADMIN", "INTEGRATION_ADMIN", "AUDITOR", "VIEWER"], tenant_ids=[],
                       must_change_password=not s.bootstrap_admin_password))
    db.commit()
    return None if s.bootstrap_admin_password else pw
