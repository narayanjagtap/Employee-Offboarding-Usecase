"""Cryptographic hashing, token generation, constant-time compare, and Admin/QA auth helpers."""

import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Iterable

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_pwd_hasher = PasswordHasher()


def hash_client_secret(raw_secret: str) -> str:
    """Hash simulator client_secret with Argon2id (never store plaintext)."""
    return _pwd_hasher.hash(raw_secret)


def verify_client_secret(raw_secret: str, secret_hash: str) -> bool:
    """Constant-time verification of client_secret against Argon2id hash."""
    try:
        return _pwd_hasher.verify(secret_hash, raw_secret)
    except VerifyMismatchError:
        return False


def generate_opaque_token() -> tuple[str, str]:
    """Generate high-entropy opaque Bearer token and its SHA-256 hex digest."""
    raw = f"simtok_{secrets.token_urlsafe(32)}"
    return raw, hash_token(raw)


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest for opaque Bearer token storage and lookup."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str | None, b: str | None) -> bool:
    """Timing-safe key comparison for Admin and QA API keys."""
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def has_required_scopes(granted: Iterable[str], required: Iterable[str]) -> bool:
    """Verify every required scope exists in the token's granted scope set."""
    granted_set = set(granted)
    return all(req in granted_set for req in required)


def sha256_canonical_json(payload: dict[str, Any]) -> str:
    """Compute deterministic SHA-256 hex digest over sorted canonical JSON payload."""
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate high-entropy CSRF double-submit token."""
    return secrets.token_urlsafe(24)


def _admin_signing_key(admin_api_key: str) -> bytes:
    return hashlib.sha256(f"entra-admin-ui-signing:{admin_api_key}".encode("utf-8")).digest()


def sign_admin_session_token(admin_api_key: str, ttl_seconds: int) -> str:
    """Create HMAC-SHA256 timed Admin UI cookie value without embedding raw Admin API key."""
    expires_at = int(time.time()) + max(60, ttl_seconds)
    nonce = secrets.token_urlsafe(16)
    payload = f"{expires_at}.{nonce}"
    sig = hmac.new(_admin_signing_key(admin_api_key), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def verify_admin_session_token(token: str | None, admin_api_key: str) -> bool:
    """Verify HMAC signature and expiry of an Admin UI cookie value."""
    if not token or not admin_api_key:
        return False
    parts = token.split(".")
    if len(parts) != 3:
        return False
    exp_str, nonce, provided_sig = parts
    try:
        expires_at = int(exp_str)
    except ValueError:
        return False
    if expires_at <= int(time.time()):
        return False
    payload = f"{exp_str}.{nonce}"
    expected_sig = hmac.new(_admin_signing_key(admin_api_key), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(provided_sig.encode("utf-8"), expected_sig.encode("utf-8"))
