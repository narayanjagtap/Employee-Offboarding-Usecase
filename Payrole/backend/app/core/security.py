"""Secret hashing, opaque tokens, HMAC helpers and constant-time comparison."""

import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError, InvalidHashError

_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)


def hash_secret(raw: str) -> str:
    return _hasher.hash(raw)


def verify_secret(raw: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, raw)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def new_token() -> tuple[str, str]:
    raw = f"paysim_{secrets.token_urlsafe(32)}"
    return raw, sha256_hex(raw)


def sha256_hex(value: str | bytes) -> str:
    data = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(data).hexdigest()


def canonical_hash(payload: Any) -> str:
    return sha256_hex(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str))


def ct_equals(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def callback_signature(secret: str, timestamp: str, raw_body: bytes) -> str:
    mac = hmac.new(secret.encode("utf-8"), timestamp.encode("utf-8") + b"." + raw_body, hashlib.sha256)
    return "sha256=" + mac.hexdigest()


def sign_session(secret: str, subject: str, ttl: int) -> str:
    exp = str(int(time.time()) + max(60, ttl))
    nonce = secrets.token_urlsafe(12)
    body = f"{subject}|{exp}|{nonce}"
    sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}|{sig}"


def verify_session(secret: str, token: str | None) -> str | None:
    if not token or token.count("|") != 3:
        return None
    subject, exp, nonce, sig = token.split("|")
    expected = hmac.new(secret.encode(), f"{subject}|{exp}|{nonce}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    if not exp.isdigit() or int(exp) < int(time.time()):
        return None
    return subject
