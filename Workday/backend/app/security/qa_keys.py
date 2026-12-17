"""QA API keys (server-to-server only; created by CLI; never usable from the console frontend)."""
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.errors import DomainError
from app.models import QaApiKey
from app.security.hashing import hash_secret, verify_secret

SCOPES = {"oracle.read", "seed", "clock"}


def create(db, tenant_ids: list[int], scopes: list[str], days: int = 30) -> str:
    bad = set(scopes) - SCOPES
    if bad:
        raise ValueError(f"unknown scopes {bad}")
    prefix = secrets.token_hex(6)
    secret = secrets.token_urlsafe(32)
    db.add(QaApiKey(key_prefix=prefix, key_hash=hash_secret(secret), scopes=scopes, tenant_ids=tenant_ids,
                    expires_at=datetime.now(timezone.utc) + timedelta(days=days)))
    db.commit()
    return f"wdqa_{prefix}_{secret}"


def verify(db, presented: str | None) -> QaApiKey:
    err = DomainError("SIM-UNAUTHENTICATED", "A valid X-QA-Api-Key is required.", 401, kind="auth")
    if not presented or not presented.startswith("wdqa_"):
        raise err
    try:
        _, prefix, secret = presented.split("_", 2)
    except ValueError:
        raise err
    key = db.execute(select(QaApiKey).where(QaApiKey.key_prefix == prefix)).scalar_one_or_none()
    if not verify_secret(key.key_hash if key else None, secret) or key is None or key.disabled or key.expires_at <= datetime.now(timezone.utc):
        raise err
    return key


def require(key: QaApiKey, scope: str, tenant_id: int) -> None:
    if scope not in key.scopes or tenant_id not in key.tenant_ids:
        raise DomainError("SIM-QA-SCOPE", f"QA key lacks scope '{scope}' for this tenant.", 403, kind="permission")
