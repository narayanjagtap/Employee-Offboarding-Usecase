"""Identifier helpers: deterministic and random Workday IDs (WID = 32 lowercase hex)."""
import re
import secrets
import uuid

WID_RE = re.compile(r"^[0-9a-f]{32}$")
_NS = uuid.UUID("6f1c5c3e-8a3e-4b8e-9a51-2a9b9d0d5e10")


def det_wid(*parts: str) -> str:
    return uuid.uuid5(_NS, "|".join(parts)).hex


def new_wid() -> str:
    return secrets.token_hex(16)


def is_wid(value: str) -> bool:
    return bool(WID_RE.match(value or ""))


def new_request_id() -> str:
    return "req-wd-" + secrets.token_hex(10)
