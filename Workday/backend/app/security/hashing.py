"""Password/secret hashing (Argon2id), token digests and at-rest encryption for webhook secrets."""
import base64
import hashlib
import hmac
import os
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=1)
_ph_fast = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1)  # test mode only (keeps suite fast)


def _hasher() -> PasswordHasher:
    return _ph_fast if get_settings().mode == "test" else _ph


def hash_secret(value: str) -> str:
    return _hasher().hash(value)


def verify_secret(stored: str | None, value: str) -> bool:
    if not stored:
        # constant-ish work to avoid a timing oracle on unknown principals
        try:
            _ph_fast.verify(_DUMMY, value)
        except Exception:
            pass
        return False
    try:
        return _ph.verify(stored, value)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


_DUMMY = _ph_fast.hash("dummy-value-for-timing")


def sha256(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


def session_digest(value: str) -> bytes:
    return hmac.new(get_settings().session_pepper.encode(), value.encode(), hashlib.sha256).digest()


def random_secret(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def _key() -> bytes:
    raw = get_settings().data_key
    if not raw:
        # development fallback: derived from pepper so encryption still works; documented as not for production-like
        return hashlib.sha256(("wdsim-dev-key|" + get_settings().session_pepper).encode()).digest()
    key = base64.b64decode(raw)
    if len(key) != 32:
        raise RuntimeError("WD_SIM_DATA_KEY must be 32 bytes base64")
    return key


def encrypt(plaintext: str) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(_key()).encrypt(nonce, plaintext.encode(), b"wdsim")


def decrypt(blob: bytes) -> str:
    return AESGCM(_key()).decrypt(blob[:12], blob[12:], b"wdsim").decode()
